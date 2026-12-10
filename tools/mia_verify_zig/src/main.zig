//! mia_verify — MIA 학교 배포판의 독립 검증 도구(Zig). Python/Go 승인 체계의 세 번째
//! 축. 여기서는 새로운 범용 암호화를 구현하지 않는다 — 기존 해시(SHA-256)로
//! "MIA_무결성.json" 기준과 지금 파일을 비교하거나(deploy), ".mia" 편지의 머리말
//! 형식만 본다(letter, 복호화는 안 함).
//!
//! 사용법: mia_verify deploy <폴더>   또는   mia_verify letter <파일>
//! 출력  : stdout 한 줄 JSON {"ok":bool,"reason":string}
//! 종료코드: 0 = 승인, 그 외 = 거부(Go 쪽이 1차로 보는 값. JSON 은 이유를 보여줄 뿐).
//!
//! Zig 0.17 은 모든 파일 입출력에 std.Io 값을 명시적으로 받는다(과거의 전역
//! std.Io.Dir.cwd() 만으로 되던 방식과 다르다) — 그래서 io 를 거의 모든 함수에 넘긴다.

const std = @import("std");

const Result = struct {
    ok: bool,
    reason: []const u8,
};

fn printResultAndExit(io: std.Io, result: Result) noreturn {
    var buf: [4096]u8 = undefined;
    var fw = std.Io.File.stdout().writer(io, &buf);
    const w = &fw.interface;
    std.json.Stringify.value(result, .{}, w) catch {};
    w.writeByte('\n') catch {};
    w.flush() catch {};
    std.process.exit(if (result.ok) 0 else 1);
}

fn hex32(bytes: [32]u8) [64]u8 {
    const digits = "0123456789abcdef";
    var out: [64]u8 = undefined;
    for (bytes, 0..) |b, i| {
        out[i * 2] = digits[b >> 4];
        out[i * 2 + 1] = digits[b & 0x0f];
    }
    return out;
}

fn sha256Hex(io: std.Io, allocator: std.mem.Allocator, path: []const u8) ![64]u8 {
    const data = try std.Io.Dir.cwd().readFileAlloc(io, path, allocator, .limited(64 << 20));
    defer allocator.free(data);
    var hasher = std.crypto.hash.sha2.Sha256.init(.{});
    hasher.update(data);
    var digest: [32]u8 = undefined;
    hasher.final(&digest);
    return hex32(digest);
}

/// verifyDeploy 는 "MIA_무결성.json"(기존 tools/mia_integrity.ps1 이 만드는 것과 같은
/// 포맷)에 적힌 모든 파일의 크기·SHA-256 을 다시 계산해 맞춰 본다. 이 기준 목록 자체가
/// "필수 구성 요소 목록"을 겸한다 — 따로 하드코딩하지 않는다(기존 도구와 중복 없이).
fn verifyDeploy(io: std.Io, allocator: std.mem.Allocator, dir: []const u8) !Result {
    const manifest_path = try std.fs.path.join(allocator, &.{ dir, "MIA_\xeb\xac\xb4\xea\xb2\xb0\xec\x84\xb1.json" });
    defer allocator.free(manifest_path);

    const manifest_text = std.Io.Dir.cwd().readFileAlloc(io, manifest_path, allocator, .limited(16 << 20)) catch {
        return Result{ .ok = false, .reason = "무결성 기준 파일이 없습니다" };
    };
    defer allocator.free(manifest_text);

    const parsed = std.json.parseFromSlice(std.json.Value, allocator, manifest_text, .{}) catch {
        return Result{ .ok = false, .reason = "무결성 기준 파일이 손상되었습니다" };
    };
    defer parsed.deinit();

    const root = parsed.value;
    const files = switch (root) {
        .object => |o| o.get("files") orelse return Result{ .ok = false, .reason = "무결성 기준 형식이 맞지 않습니다" },
        else => return Result{ .ok = false, .reason = "무결성 기준 형식이 맞지 않습니다" },
    };
    const file_map = switch (files) {
        .object => |o| o,
        else => return Result{ .ok = false, .reason = "무결성 기준 형식이 맞지 않습니다" },
    };

    var missing: u32 = 0;
    var changed: u32 = 0;
    var checked: u32 = 0;

    var it = file_map.iterator();
    while (it.next()) |entry| {
        const rel = entry.key_ptr.*;
        const info = switch (entry.value_ptr.*) {
            .object => |o| o,
            else => {
                changed += 1;
                continue;
            },
        };
        const want_size: i64 = switch (info.get("size") orelse .null) {
            .integer => |n| n,
            else => -1,
        };
        const want_sha = switch (info.get("sha256") orelse .null) {
            .string => |s| s,
            else => "",
        };

        const full = try std.fs.path.join(allocator, &.{ dir, rel });
        defer allocator.free(full);

        const stat = std.Io.Dir.cwd().statFile(io, full, .{}) catch {
            missing += 1;
            continue;
        };
        checked += 1;
        if (@as(i64, @intCast(stat.size)) != want_size) {
            changed += 1;
            continue;
        }
        const got = sha256Hex(io, allocator, full) catch {
            changed += 1;
            continue;
        };
        if (!std.mem.eql(u8, &got, want_sha)) changed += 1;
    }

    if (missing == 0 and changed == 0) {
        return Result{ .ok = true, .reason = "" };
    }
    const reason = try std.fmt.allocPrint(allocator, "배포 무결성 불일치: 확인 {d}개 중 없어짐 {d}개, 바뀜 {d}개", .{ checked, missing, changed });
    return Result{ .ok = false, .reason = reason };
}

const MiaMagic = "MIA\x1a";
const MaxTextBytes: u32 = 8 << 20;
// 버전별 전체 파일 최소 바이트 수(머리말+꼬리표). mia_letter.py 의 같은 표와 반드시 맞아야 한다.
fn minSizeFor(version: u8) ?usize {
    return switch (version) {
        1 => 28,
        2 => 80,
        3 => 132,
        else => null,
    };
}

/// verifyLetterBytes 는 ".mia" 편지의 머리말 형식만 본다 — 복호화는 하지 않는다.
fn verifyLetterBytes(data: []const u8) Result {
    if (data.len < 12 or !std.mem.eql(u8, data[0..4], MiaMagic)) {
        return Result{ .ok = false, .reason = "MIA 편지 형식이 아닙니다(머리말 표시가 다릅니다)" };
    }
    const version = data[4];
    const min_size = minSizeFor(version) orelse
        return Result{ .ok = false, .reason = "알 수 없는 편지 버전입니다" };
    if (data.len < min_size) {
        return Result{ .ok = false, .reason = "편지 머리말이 끊겨 있습니다" };
    }
    const size = std.mem.readInt(u32, data[8..12], .little);
    if (size > MaxTextBytes) {
        return Result{ .ok = false, .reason = "편지에 적힌 글 길이가 너무 큽니다" };
    }
    return Result{ .ok = true, .reason = "" };
}

fn verifyLetter(io: std.Io, allocator: std.mem.Allocator, path: []const u8) !Result {
    const data = std.Io.Dir.cwd().readFileAlloc(io, path, allocator, .limited(16 << 20)) catch {
        return Result{ .ok = false, .reason = "편지 파일을 읽을 수 없습니다" };
    };
    defer allocator.free(data);
    return verifyLetterBytes(data);
}

pub fn main(init: std.process.Init) !void {
    const io = init.io;
    const gpa = init.gpa;

    var it = try std.process.Args.Iterator.initAllocator(init.minimal.args, gpa);
    defer it.deinit();
    _ = it.next(); // 프로그램 이름

    const mode = it.next() orelse
        printResultAndExit(io, .{ .ok = false, .reason = "사용법: mia_verify <deploy|letter> <경로>" });
    const path = it.next() orelse
        printResultAndExit(io, .{ .ok = false, .reason = "사용법: mia_verify <deploy|letter> <경로>" });

    const result = blk: {
        if (std.mem.eql(u8, mode, "deploy")) {
            break :blk verifyDeploy(io, gpa, path) catch |err| Result{
                .ok = false,
                .reason = std.fmt.allocPrint(gpa, "검사 중 오류: {t}", .{err}) catch "검사 중 오류",
            };
        } else if (std.mem.eql(u8, mode, "letter")) {
            break :blk verifyLetter(io, gpa, path) catch |err| Result{
                .ok = false,
                .reason = std.fmt.allocPrint(gpa, "검사 중 오류: {t}", .{err}) catch "검사 중 오류",
            };
        } else {
            break :blk Result{ .ok = false, .reason = "알 수 없는 검사 종류입니다" };
        }
    };
    printResultAndExit(io, result);
}

test "verifyLetterBytes accepts a well-formed v3 header" {
    var data: [150]u8 = undefined;
    @memset(&data, 0);
    @memcpy(data[0..4], MiaMagic);
    data[4] = 3;
    std.mem.writeInt(u32, data[8..12], 100, .little);
    const r = verifyLetterBytes(&data);
    try std.testing.expect(r.ok);
}

test "verifyLetterBytes rejects wrong magic" {
    var data: [150]u8 = undefined;
    @memset(&data, 0);
    @memcpy(data[0..4], "NOPE");
    const r = verifyLetterBytes(&data);
    try std.testing.expect(!r.ok);
}

test "verifyLetterBytes rejects truncated v3 header" {
    var data: [50]u8 = undefined; // v3 는 132바이트 필요
    @memset(&data, 0);
    @memcpy(data[0..4], MiaMagic);
    data[4] = 3;
    const r = verifyLetterBytes(&data);
    try std.testing.expect(!r.ok);
}

test "verifyLetterBytes rejects unknown version" {
    var data: [150]u8 = undefined;
    @memset(&data, 0);
    @memcpy(data[0..4], MiaMagic);
    data[4] = 9;
    const r = verifyLetterBytes(&data);
    try std.testing.expect(!r.ok);
}

test "verifyLetterBytes rejects oversized declared length" {
    var data: [150]u8 = undefined;
    @memset(&data, 0);
    @memcpy(data[0..4], MiaMagic);
    data[4] = 3;
    std.mem.writeInt(u32, data[8..12], MaxTextBytes + 1, .little);
    const r = verifyLetterBytes(&data);
    try std.testing.expect(!r.ok);
}

test "verifyDeploy approves when files match the manifest" {
    const allocator = std.testing.allocator;
    const io = std.testing.io;
    var tmp = std.testing.tmpDir(.{});
    defer tmp.cleanup();

    try tmp.dir.writeFile(io, .{ .sub_path = "a.txt", .data = "hello" });
    const digest = blk: {
        var hasher = std.crypto.hash.sha2.Sha256.init(.{});
        hasher.update("hello");
        var d: [32]u8 = undefined;
        hasher.final(&d);
        break :blk hex32(d);
    };
    const manifest = try std.fmt.allocPrint(allocator,
        "{{\"made\":\"now\",\"count\":1,\"files\":{{\"a.txt\":{{\"size\":5,\"sha256\":\"{s}\"}}}}}}",
        .{digest});
    defer allocator.free(manifest);
    try tmp.dir.writeFile(io, .{ .sub_path = "MIA_\xeb\xac\xb4\xea\xb2\xb0\xec\x84\xb1.json", .data = manifest });

    var path_buf: [std.Io.Dir.max_path_bytes]u8 = undefined;
    const len = try tmp.dir.realPath(io, &path_buf);
    const r = try verifyDeploy(io, allocator, path_buf[0..len]);
    defer if (r.reason.len > 0) allocator.free(r.reason);
    try std.testing.expect(r.ok);
}

test "verifyDeploy rejects a changed file" {
    const allocator = std.testing.allocator;
    const io = std.testing.io;
    var tmp = std.testing.tmpDir(.{});
    defer tmp.cleanup();

    try tmp.dir.writeFile(io, .{ .sub_path = "a.txt", .data = "tampered" });
    const manifest = "{\"made\":\"now\",\"count\":1,\"files\":{\"a.txt\":{\"size\":5,\"sha256\":\"deadbeef\"}}}";
    try tmp.dir.writeFile(io, .{ .sub_path = "MIA_\xeb\xac\xb4\xea\xb2\xb0\xec\x84\xb1.json", .data = manifest });

    var path_buf: [std.Io.Dir.max_path_bytes]u8 = undefined;
    const len = try tmp.dir.realPath(io, &path_buf);
    const r = try verifyDeploy(io, allocator, path_buf[0..len]);
    defer if (r.reason.len > 0) allocator.free(r.reason);
    try std.testing.expect(!r.ok);
}

test "verifyDeploy rejects a missing manifest" {
    const allocator = std.testing.allocator;
    const io = std.testing.io;
    var tmp = std.testing.tmpDir(.{});
    defer tmp.cleanup();
    var path_buf: [std.Io.Dir.max_path_bytes]u8 = undefined;
    const len = try tmp.dir.realPath(io, &path_buf);
    const r = try verifyDeploy(io, allocator, path_buf[0..len]);
    try std.testing.expect(!r.ok);
}

test "verifyDeploy rejects a corrupted (not just missing) manifest" {
    const allocator = std.testing.allocator;
    const io = std.testing.io;
    var tmp = std.testing.tmpDir(.{});
    defer tmp.cleanup();

    try tmp.dir.writeFile(io, .{ .sub_path = "a.txt", .data = "hello" });
    // 유효한 JSON 이 아니다 — "손상"과 "없음"은 서로 다른 실패라서 따로 시험한다.
    try tmp.dir.writeFile(io, .{ .sub_path = "MIA_\xeb\xac\xb4\xea\xb2\xb0\xec\x84\xb1.json", .data = "{ 이건 JSON 이 아님 ..." });

    var path_buf: [std.Io.Dir.max_path_bytes]u8 = undefined;
    const len = try tmp.dir.realPath(io, &path_buf);
    const r = try verifyDeploy(io, allocator, path_buf[0..len]);
    try std.testing.expect(!r.ok);
}
