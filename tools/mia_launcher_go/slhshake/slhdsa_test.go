package slhshake

import (
	"bytes"
	"crypto/rand"
	"testing"
)

func seeds(t *testing.T) (skSeed, skPRF, pkSeed []byte) {
	skSeed, skPRF, pkSeed = make([]byte, N), make([]byte, N), make([]byte, N)
	for _, b := range [][]byte{skSeed, skPRF, pkSeed} {
		if _, err := rand.Read(b); err != nil {
			t.Fatal(err)
		}
	}
	return
}

func TestKeypairSizes(t *testing.T) {
	skSeed, skPRF, pkSeed := seeds(t)
	sk, pk := Keypair(skSeed, skPRF, pkSeed)
	if len(sk) != SKBytes {
		t.Fatalf("sk size: got %d want %d", len(sk), SKBytes)
	}
	if len(pk) != PKBytes {
		t.Fatalf("pk size: got %d want %d", len(pk), PKBytes)
	}
}

func TestSignVerifyRoundTrip(t *testing.T) {
	skSeed, skPRF, pkSeed := seeds(t)
	sk, pk := Keypair(skSeed, skPRF, pkSeed)
	ctx := []byte("mia-launcher-manifest")

	for _, msg := range [][]byte{
		[]byte(""),
		[]byte("a"),
		[]byte("MIA 기록 복원 마법사 — 해시 목록"),
		bytes.Repeat([]byte("x"), 10000),
	} {
		sig := Sign(msg, sk, ctx)
		if len(sig) != SigBytes {
			t.Fatalf("sig size: got %d want %d", len(sig), SigBytes)
		}
		if !Verify(msg, sig, pk, ctx) {
			t.Fatalf("verify failed for message of length %d", len(msg))
		}
	}
}

func TestVerifyRejectsTamperedMessage(t *testing.T) {
	skSeed, skPRF, pkSeed := seeds(t)
	sk, pk := Keypair(skSeed, skPRF, pkSeed)
	ctx := []byte("ctx")
	msg := []byte("hash-manifest-v1: a.txt=deadbeef")
	sig := Sign(msg, sk, ctx)

	if !Verify(msg, sig, pk, ctx) {
		t.Fatal("sanity check: untampered signature should verify")
	}
	tampered := append([]byte(nil), msg...)
	tampered[0] ^= 1
	if Verify(tampered, sig, pk, ctx) {
		t.Fatal("verification succeeded on a tampered message")
	}
}

func TestVerifyRejectsTamperedSignature(t *testing.T) {
	skSeed, skPRF, pkSeed := seeds(t)
	sk, pk := Keypair(skSeed, skPRF, pkSeed)
	ctx := []byte("ctx")
	msg := []byte("manifest")
	sig := Sign(msg, sk, ctx)

	// 서명의 여러 위치(앞쪽 FORS 비밀값, 뒤쪽 하이퍼트리 인증 경로)를 한 바이트씩 뒤집어서
	// 전부 거부되는지 — 어느 한 자리만 검증하는 버그를 잡는다.
	positions := []int{0, N, N * 2, len(sig) / 4, len(sig) / 2, len(sig) - N, len(sig) - 1}
	for _, pos := range positions {
		bad := append([]byte(nil), sig...)
		bad[pos] ^= 1
		if Verify(msg, bad, pk, ctx) {
			t.Fatalf("verification succeeded with byte %d of the signature flipped", pos)
		}
	}
}

func TestVerifyRejectsWrongPublicKey(t *testing.T) {
	skSeed, skPRF, pkSeed := seeds(t)
	sk, _ := Keypair(skSeed, skPRF, pkSeed)
	msg := []byte("manifest")
	sig := Sign(msg, sk, nil)

	_, otherPK := Keypair(seeds(t))
	if Verify(msg, sig, otherPK, nil) {
		t.Fatal("verification succeeded with a different keypair's public key")
	}
}

func TestVerifyRejectsWrongContext(t *testing.T) {
	skSeed, skPRF, pkSeed := seeds(t)
	sk, pk := Keypair(skSeed, skPRF, pkSeed)
	msg := []byte("manifest")
	sig := Sign(msg, sk, []byte("context-a"))
	if Verify(msg, sig, pk, []byte("context-b")) {
		t.Fatal("verification succeeded under the wrong context string")
	}
}

func TestVerifyRejectsMalformedLengths(t *testing.T) {
	skSeed, skPRF, pkSeed := seeds(t)
	sk, pk := Keypair(skSeed, skPRF, pkSeed)
	msg := []byte("manifest")
	sig := Sign(msg, sk, nil)

	if Verify(msg, sig[:len(sig)-1], pk, nil) {
		t.Fatal("verification succeeded on a truncated signature")
	}
	if Verify(msg, append(append([]byte(nil), sig...), 0), pk, nil) {
		t.Fatal("verification succeeded on an over-long signature")
	}
	if Verify(msg, sig, pk[:len(pk)-1], nil) {
		t.Fatal("verification succeeded with a truncated public key")
	}
}

// 결정적인지(같은 입력이면 항상 같은 서명) — opt_rand = PK.seed 고정이라 그래야 한다.
func TestSignIsDeterministic(t *testing.T) {
	skSeed, skPRF, pkSeed := seeds(t)
	sk, _ := Keypair(skSeed, skPRF, pkSeed)
	msg := []byte("same message")
	a := Sign(msg, sk, []byte("ctx"))
	b := Sign(msg, sk, []byte("ctx"))
	if !bytes.Equal(a, b) {
		t.Fatal("Sign produced different output for the same input")
	}
}
