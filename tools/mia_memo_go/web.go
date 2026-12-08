// 브라우저 메모장 (Linux 기본, Windows 에서는 --web 으로 또는 창을 못 만들 때).
// 내 컴퓨터 안(127.0.0.1)에만 열리는 아주 작은 HTTP 서버를 직접 구현하고(net 패키지만),
// 기본 브라우저 창에 메모장 화면을 연다. net/http, encoding/json, fmt 를 쓰지 않아 가볍다.
//
// 안전: 실행할 때마다 새 비밀 표(토큰)를 만들고, 표가 없거나 Host 가 127.0.0.1 이 아니면 거절한다.
// 탭을 닫으면 몇 초 뒤 프로그램도 끝난다.
package main

import (
	"bufio"
	"crypto/subtle"
	"errors"
	"io"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"time"
)

// maxLineBytes: 요청 줄·머리글 한 줄의 한도. 몸통(Content-Length)은 이미 1MB 로 막아 두는데,
// 그 검사 이전 단계(줄바꿈을 찾는 readLine)는 한도가 없어서 토큰 확인 전에 줄바꿈 없는
// 데이터를 한없이 먹여 메모리를 불릴 수 있었다(하루카가 64MB 를 캡 없이 그대로 먹인 것으로 확인).
const maxLineBytes = 8192

var errLineTooLong = errors.New("line too long")

// safeHandle 은 h 를 부르다 패닉이 나도 그 자리에서 거두고 goroutine 밖으로 내보내지 않는다.
// Go 는 goroutine 에서 못 잡은 패닉이면 프로그램 전체를 끝내 버린다(main() 의 defer guard() 는
// 이 연결 처리 goroutine까지는 지키지 않는다) — 한 연결의 이상한 입력 때문에 다른 연결·이 세션
// 전체가 죽으면 안 된다.
func safeHandle(h func()) {
	defer func() {
		if r := recover(); r != nil {
			os.Stderr.WriteString("MIA 메모장(브라우저): 한 연결에서 문제가 생겨 그 연결만 끝냈습니다.\n")
		}
	}()
	h()
}

// readLine 은 delim(\n) 까지 한 줄을, 길어도 maxLineBytes 를 넘기 전에 포기한다.
// bufio.Reader.ReadString 은 전체 길이에 한도가 없어 그대로 쓰면 안 된다.
func readLine(r *bufio.Reader, max int) (string, error) {
	var buf []byte
	for {
		chunk, err := r.ReadSlice('\n')
		buf = append(buf, chunk...)
		if len(buf) > max {
			return "", errLineTooLong
		}
		if err == nil {
			return string(buf), nil
		}
		if err == bufio.ErrBufferFull {
			continue // 줄 끝을 아직 못 찾음 — 위의 길이 검사가 전체 한도를 지킨다
		}
		return "", err
	}
}

type server struct {
	mu       sync.Mutex
	path     string
	name     string
	raw      string // 말을 듣기 전에는 비어 있음
	locked   bool
	info     *sealInfo
	body     string
	reply    string
	token    string
	host     string
	lastPing time.Time
	quitAt   time.Time
}

// jsonStr: JSON 문자열 하나를 만든다.
func jsonStr(s string) string {
	var b strings.Builder
	b.Grow(len(s) + 16)
	b.WriteByte('"')
	for _, r := range s {
		switch {
		case r == '"' || r == '\\':
			b.WriteByte('\\')
			b.WriteRune(r)
		case r == '\n':
			b.WriteString(`\n`)
		case r == '\r':
			b.WriteString(`\r`)
		case r < 0x20 || r == 0x2028 || r == 0x2029:
			h := strconv.FormatInt(int64(r), 16)
			b.WriteString(`\u` + strings.Repeat("0", 4-len(h)) + h)
		default:
			b.WriteRune(r)
		}
	}
	b.WriteByte('"')
	return b.String()
}

func respond(c net.Conn, status, ctype, body string) {
	h := "HTTP/1.1 " + status + "\r\nConnection: close\r\nCache-Control: no-store\r\nReferrer-Policy: no-referrer\r\nX-Content-Type-Options: nosniff\r\n"
	if ctype != "" {
		h += "Content-Type: " + ctype + "\r\n"
	}
	if strings.HasPrefix(ctype, "text/html") {
		h += "Content-Security-Policy: default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'\r\n"
	}
	h += "Content-Length: " + strconv.Itoa(len(body)) + "\r\n\r\n"
	c.Write([]byte(h + body))
}

func (s *server) handle(c net.Conn) {
	defer c.Close()
	c.SetDeadline(time.Now().Add(10 * time.Second))
	r := bufio.NewReaderSize(c, 4096)
	line, err := readLine(r, maxLineBytes)
	if err != nil {
		return
	}
	parts := strings.Fields(line)
	if len(parts) < 2 {
		return
	}
	method, target := parts[0], parts[1]
	var token, host string
	length := 0
	for n := 0; n < 64; n++ {
		h, err := readLine(r, maxLineBytes)
		if err != nil {
			return
		}
		h = strings.TrimRight(h, "\r\n")
		if h == "" {
			break
		}
		k, v, _ := strings.Cut(h, ":")
		v = strings.TrimSpace(v)
		switch strings.ToLower(k) {
		case "x-mia-token":
			token = v
		case "host":
			host = v
		case "content-length":
			length, _ = strconv.Atoi(v)
		}
	}
	path, query, _ := strings.Cut(target, "?")
	if token == "" {
		for _, kv := range strings.Split(query, "&") {
			if t, ok := strings.CutPrefix(kv, "t="); ok {
				token = t
			}
		}
	}
	if host != s.host || subtle.ConstantTimeCompare([]byte(token), []byte(s.token)) != 1 {
		respond(c, "403 Forbidden", "text/plain", "forbidden")
		return
	}
	if length < 0 || length > 1<<20 {
		respond(c, "413 Payload Too Large", "text/plain", "too large")
		return
	}
	if (method == "GET") != (length == 0) && path != "/api/quit" && path != "/api/ping" {
		respond(c, "400 Bad Request", "text/plain", "bad request")
		return
	}
	body := make([]byte, length)
	if _, err := io.ReadFull(r, body); err != nil {
		return
	}

	s.mu.Lock()
	defer s.mu.Unlock()
	switch {
	case method == "GET" && path == "/":
		respond(c, "200 OK", "text/html; charset=utf-8", pageFilled)
	case method == "GET" && path == "/api/letter":
		if s.locked && s.info == nil {
			respond(c, "200 OK", "application/json; charset=utf-8", `{"name":`+jsonStr(s.name)+`,"locked":true}`)
			return
		}
		seal, rs := "none", "none"
		if s.info != nil {
			seal = "bad"
			if s.info.sealed {
				seal = "ok"
			}
			if s.info.replySigned == 1 {
				rs = "ok"
			} else if s.info.replySigned == -1 {
				rs = "bad"
			}
		}
		respond(c, "200 OK", "application/json; charset=utf-8",
			`{"name":`+jsonStr(s.name)+`,"body":`+jsonStr(s.body)+`,"reply":`+jsonStr(s.reply)+`,"seal":"`+seal+`","rsig":"`+rs+`"}`)
	case method == "POST" && path == "/api/word":
		text, info, err := ReadLetter(s.path, string(body))
		repairNote := ""
		if err != nil {
			// 안 열리면 MIA 수리기사가 같은 말로 살펴보고, 확인되면 고쳐서 연다
			r := Repair(s.path, string(body), false)
			if !r.OK {
				msg := wrongWordText
				if !r.WrongWord {
					msg = r.Report()
				}
				respond(c, "200 OK", "application/json", `{"ok":false,"error":`+jsonStr(msg)+`}`)
				return
			}
			text, info, s.path, s.name, repairNote = r.Text, r.Info, r.Path, filepath.Base(r.Path), r.Report()
		}
		s.info = info
		s.body, s.reply = splitLetter(text)
		respond(c, "200 OK", "application/json", `{"ok":true,"repair":`+jsonStr(repairNote)+`}`)
	case method == "POST" && path == "/api/save":
		if s.locked && s.info == nil {
			respond(c, "403 Forbidden", "text/plain", "locked")
			return
		}
		text := joinLetter(s.body, string(body))
		if err := WriteLetter(s.path, text, s.info, Stamp17()); err != nil {
			respond(c, "200 OK", "application/json", `{"ok":false,"error":`+jsonStr(err.Error())+`}`)
			return
		}
		_, s.reply = splitLetter(text)
		signed := "false"
		if s.info != nil && s.info.replySigned == 1 {
			signed = "true"
		}
		respond(c, "200 OK", "application/json", `{"ok":true,"signed":`+signed+`}`)
		go releaseMemory()
	case path == "/api/ping":
		s.lastPing = time.Now()
		respond(c, "204 No Content", "", "")
	case method == "POST" && path == "/api/quit":
		// 새로고침일 수도 있으니 바로 끝내지 않는다. 몇 초 안에 다시 신호가 오면 계속 연다.
		s.quitAt = time.Now()
		respond(c, "204 No Content", "", "")
	default:
		respond(c, "404 Not Found", "text/plain", "not found")
	}
}

func openBrowser(url string) error {
	switch runtime.GOOS {
	case "windows":
		return exec.Command("rundll32", "url.dll,FileProtocolHandler", url).Start()
	case "darwin":
		return exec.Command("open", url).Start()
	}
	return exec.Command("xdg-open", url).Start()
}

func newToken() string {
	b := make([]byte, 24)
	if f, err := os.Open("/dev/urandom"); err == nil {
		io.ReadFull(f, b)
		f.Close()
	} else {
		n := time.Now().UnixNano()
		for i := range b {
			b[i] = byte(n >> (i % 8 * 8))
		}
	}
	const digits = "0123456789abcdef"
	out := make([]byte, len(b)*2)
	for i, x := range b {
		out[i*2], out[i*2+1] = digits[x>>4], digits[x&15]
	}
	return string(out)
}

// runWeb 은 브라우저 창에 메모장을 띄우고, 탭이 닫힐 때까지 기다린다.
func runWeb(path, text string) error {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return err
	}
	s := &server{path: path, name: filepath.Base(path), token: newToken(), host: ln.Addr().String()}
	s.locked = isWordLocked(path)
	if !s.locked && text == "" {
		if _, err := ReadText(path); err != nil {
			s.locked = true // 머리말이 상한 잠긴 편지 — 말을 받으면 수리기사가 살펴본다(/api/word)
		}
	}
	if !s.locked {
		s.body, s.reply = splitLetter(text)
	}

	releaseMemory()                 // 불러오기에 쓴 임시 버퍼를 돌려준다
	slots := make(chan struct{}, 8) // 동시에 받는 연결은 8개까지
	go safeHandle(func() {
		for {
			c, err := ln.Accept()
			if err != nil {
				return
			}
			slots <- struct{}{}
			go func() {
				defer func() { <-slots }()
				safeHandle(func() { s.handle(c) })
			}()
		}
	})

	url := "http://" + s.host + "/?t=" + s.token
	if os.Getenv("MIA_MEMO_NO_BROWSER") != "" || openBrowser(url) != nil {
		os.Stdout.WriteString(url + "\n")
	}

	// 탭을 닫으면(끝내기 신호 뒤 4초 동안 다시 신호가 없으면) 끝낸다.
	// 신호가 아예 끊겨도 3분 뒤에는 끝낸다(백그라운드 탭은 브라우저가 타이머를 늦추므로 넉넉하게).
	start := time.Now()
	for range time.Tick(time.Second) {
		s.mu.Lock()
		last, q := s.lastPing, s.quitAt
		s.mu.Unlock()
		closed := !q.IsZero() && last.Before(q) && time.Since(q) > 4*time.Second
		if closed || (last.IsZero() && time.Since(start) > 2*time.Minute) || (!last.IsZero() && time.Since(last) > 3*time.Minute) {
			ln.Close()
			return nil
		}
	}
	return nil
}
