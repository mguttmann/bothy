// SPDX-License-Identifier: Apache-2.0

package localchan

import (
	"errors"
	"fmt"
	"io"
	"net"
	"os"
	"runtime"
	"testing"
	"time"

	"golang.org/x/sys/windows"

	"github.com/OWNER/bothy/services/host/internal/platform/testkit"
)

// TestPipeWritesWhileAReadIsPending: each end of a helper pipe writes while a read of its own is
// still waiting, as the session channel of a helper does (it reads the next message while a
// goroutine answers hello). On a synchronous handle Windows queues the write behind the pending
// read, so the answer never left and the host service saw helper_unreachable after its bound
// (V1-13/9, run 46122005337).
func TestPipeWritesWhileAReadIsPending(t *testing.T) {
	u, err := windows.GetCurrentProcessToken().GetTokenUser()
	if err != nil {
		t.Fatal(err)
	}
	path := fmt.Sprintf(`\\.\pipe\bothy-localchan-duplex-test-%d`, os.Getpid())
	l, err := ListenPipe(path, HelperPipeSDDL(u.User.Sid.String()))
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = l.Close() }()
	accepted := make(chan net.Conn, 1)
	go func() {
		c, err := l.Accept()
		if err != nil {
			t.Error(err)
		}
		accepted <- c
	}()
	client, err := dialPipe(testkit.Context(t), path)
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = client.Close() }()
	server := <-accepted
	if server == nil {
		t.FailNow()
	}
	defer func() { _ = server.Close() }()
	for _, end := range []struct {
		name          string
		writer, other net.Conn
	}{{"server", server, client}, {"client", client, server}} {
		pending := make(chan []byte, 1)
		go func() {
			b := make([]byte, 1)
			if _, err := io.ReadFull(end.writer, b); err != nil {
				b = nil
			}
			pending <- b
		}()
		time.Sleep(200 * time.Millisecond) // the read of the writing end is waiting
		wrote := make(chan error, 1)
		go func() { _, err := end.writer.Write([]byte("w")); wrote <- err }()
		select {
		case err := <-wrote:
			if err != nil {
				t.Fatalf("%s write: %v", end.name, err)
			}
		case <-time.After(testkit.Patience):
			t.Fatalf("%s: the write waited behind its own pending read", end.name)
		}
		got := make([]byte, 1)
		if _, err := io.ReadFull(end.other, got); err != nil || string(got) != "w" {
			t.Fatalf("%s: the other end read %q, %v", end.name, got, err)
		}
		// Release the pending read of the writing end.
		if _, err := end.other.Write([]byte("r")); err != nil {
			t.Fatal(err)
		}
		if b := <-pending; string(b) != "r" {
			t.Fatalf("%s: pending read got %q", end.name, b)
		}
	}
}

// TestPipeCloseEndsAccept: Close of a pipe listener ends an Accept that waits for a client
// (D-M2-42-29: a synchronous ConnectNamedPipe never returned).
func TestPipeCloseEndsAccept(t *testing.T) {
	u, err := windows.GetCurrentProcessToken().GetTokenUser()
	if err != nil {
		t.Fatal(err)
	}
	path := fmt.Sprintf(`\\.\pipe\bothy-localchan-close-test-%d`, os.Getpid())
	l, err := ListenPipe(path, HelperPipeSDDL(u.User.Sid.String()))
	if err != nil {
		t.Fatal(err)
	}
	done := make(chan error, 1)
	go func() { _, err := l.Accept(); done <- err }()
	time.Sleep(200 * time.Millisecond) // Accept waits for a client
	_ = l.Close()
	select {
	case err := <-done:
		if !errors.Is(err, net.ErrClosed) {
			t.Fatalf("Accept after Close: %v, want net.ErrClosed", err)
		}
	case <-time.After(testkit.Patience):
		t.Fatal("Close did not end the waiting Accept")
	}
}

// TestPipeCloseEndsAcceptAtAnyStackDepth: Close ends a waiting Accept also when the stack of the
// accepting goroutine grows between ConnectNamedPipe and the wait. The OVERLAPPED of the pending
// connect lay on that stack; a growth copied it away from the address the system holds, so the
// cancel of Close found no I/O and the wait for its result never ended: a helper service that
// did not stop (#622, V1-13). Each depth starts a fresh goroutine, whose small stack must grow
// at some depth of the sweep.
func TestPipeCloseEndsAcceptAtAnyStackDepth(t *testing.T) {
	u, err := windows.GetCurrentProcessToken().GetTokenUser()
	if err != nil {
		t.Fatal(err)
	}
	for depth := range 160 {
		path := fmt.Sprintf(`\\.\pipe\bothy-localchan-depth-test-%d-%d-%d`, os.Getpid(), time.Now().UnixNano(), depth)
		l, err := ListenPipe(path, HelperPipeSDDL(u.User.Sid.String()))
		if err != nil {
			t.Fatal(err)
		}
		done := make(chan error, 1)
		go atDepth(depth, func() { _, err := l.Accept(); done <- err })
		time.Sleep(20 * time.Millisecond) // Accept waits for a client
		_ = l.Close()
		select {
		case err := <-done:
			if !errors.Is(err, net.ErrClosed) {
				t.Fatalf("depth %d: Accept after Close: %v, want net.ErrClosed", depth, err)
			}
		case <-time.After(testkit.Patience):
			t.Fatalf("depth %d: Close did not end the waiting Accept", depth)
		}
	}
}

// atDepth calls f below depth frames of about 100 bytes each.
func atDepth(depth int, f func()) {
	var pad [96]byte
	if depth == 0 {
		f()
		return
	}
	pad[depth%len(pad)] = 1
	atDepth(depth-1, f)
	runtime.KeepAlive(pad)
}

// TestPipeWaitsForTheNextClientBetweenAccepts: once Accept returned a connection, the next
// instance of the pipe already waits, so a client that dials before the server calls Accept
// again connects instead of failing with "The system cannot find the file specified" (no
// instance of the name existed; TestListenServesASecondConnection of internal/confirm in run
// 46345351097, #622).
func TestPipeWaitsForTheNextClientBetweenAccepts(t *testing.T) {
	u, err := windows.GetCurrentProcessToken().GetTokenUser()
	if err != nil {
		t.Fatal(err)
	}
	path := fmt.Sprintf(`\\.\pipe\bothy-localchan-between-test-%d-%d`, os.Getpid(), time.Now().UnixNano())
	l, err := ListenPipe(path, HelperPipeSDDL(u.User.Sid.String()))
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = l.Close() }()
	ctx := testkit.Context(t)
	accepted := make(chan net.Conn, 1)
	go func() {
		if c, err := l.Accept(); err == nil {
			accepted <- c
		}
	}()
	first, err := dialPipe(ctx, path)
	if err != nil {
		t.Fatalf("first dial: %v", err)
	}
	defer func() { _ = first.Close() }()
	select {
	case c := <-accepted:
		defer func() { _ = c.Close() }()
	case <-ctx.Done():
		t.Fatal("Accept did not return the first client")
	}
	second, err := dialPipe(ctx, path) // no Accept is running now
	if err != nil {
		t.Fatalf("dial between two Accepts: %v", err)
	}
	_ = second.Close()
}

// TestListenPipeOwnerIsTheCreator: the owner of a pipe is the user of the process that created
// it, also when that user is an administrator, whose token makes BUILTIN\Administrators the
// default owner. DialAdmin and DialHelper trust a pipe by its owner, so a host service whose
// account is in Administrators answered no doctor run (TestPlatform_ServiceAccountGroups, run
// 46131825212, V1-13/13). The hosted runner runs the tests elevated.
func TestListenPipeOwnerIsTheCreator(t *testing.T) {
	u, err := windows.GetCurrentProcessToken().GetTokenUser()
	if err != nil {
		t.Fatal(err)
	}
	sid := u.User.Sid.String()
	path := fmt.Sprintf(`\\.\pipe\bothy-localchan-owner-test-%d`, os.Getpid())
	l, err := ListenPipe(path, HelperPipeSDDL(sid))
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = l.Close() }()
	go func() {
		if c, err := l.Accept(); err == nil {
			_ = c.Close()
		}
	}()
	c, err := dialPipe(testkit.Context(t), path)
	if err != nil {
		t.Fatal(err)
	}
	defer func() { _ = c.Close() }()
	owner, err := pipeOwner(c.Handle())
	if err != nil {
		t.Fatal(err)
	}
	if owner != sid {
		t.Errorf("pipe owner %s, want the creating user %s (elevated: %v)", owner, sid, windows.GetCurrentProcessToken().IsElevated())
	}
}
