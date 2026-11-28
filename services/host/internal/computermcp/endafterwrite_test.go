// SPDX-License-Identifier: Apache-2.0

package computermcp

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/coder/websocket"

	"github.com/OWNER/bothy/services/host/internal/frame"
	"github.com/OWNER/bothy/services/host/internal/platform/testkit"
)

// wsPair returns a client connection to a server that keeps its end open until the test ends;
// endAfterWrite only closes the client end.
func wsPair(t *testing.T) *websocket.Conn {
	t.Helper()
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		c, err := websocket.Accept(w, r, nil)
		if err != nil {
			return
		}
		<-r.Context().Done()
		_ = c.CloseNow()
	}))
	t.Cleanup(srv.Close)
	c, resp, err := websocket.Dial(testkit.Context(t), "ws"+strings.TrimPrefix(srv.URL, "http"), nil)
	if resp != nil && resp.Body != nil {
		_ = resp.Body.Close()
	}
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = c.CloseNow() })
	return c
}

// TestEndAfterWrite: after a failed write the session ends with the close reason the reader hands
// on last, also when frames came before it; without a reason, with a closed reader or when the
// context ends first it is connection_lost (V1-13/14, the race of TestConnectionEndsWhileIdle).
func TestEndAfterWrite(t *testing.T) {
	stateFrame, err := frame.NewState(frame.State{State: frame.StateActive})
	if err != nil {
		t.Fatal(err)
	}
	for _, c := range []struct {
		name  string
		items []inbound
		close bool
		want  string
	}{
		{"close reason after a frame", []inbound{{f: stateFrame}, {err: websocket.CloseError{Code: 4100, Reason: "run_ended"}}}, false, "run_ended"},
		{"close without reason", []inbound{{err: websocket.CloseError{Code: 4100}}}, false, endConnectionLost},
		{"reader closed", nil, true, endConnectionLost},
		{"context ends first", nil, false, endConnectionLost},
	} {
		t.Run(c.name, func(t *testing.T) {
			in := make(chan inbound, len(c.items))
			for _, it := range c.items {
				in <- it
			}
			if c.close {
				close(in)
			}
			s := &session{ws: wsPair(t), in: in}
			ctx := testkit.Context(t)
			if len(c.items) == 0 && !c.close {
				cctx, cancel := context.WithCancel(ctx)
				cancel()
				ctx = cctx
			}
			var ended *endedError
			if err := s.endAfterWrite(ctx); !errors.As(err, &ended) || ended.reason != c.want {
				t.Errorf("got %v, want reason %s", err, c.want)
			}
		})
	}
}

// TestEndAfterWriteKeepsTheFirstEnd: a session that already ended keeps its first reason.
func TestEndAfterWriteKeepsTheFirstEnd(t *testing.T) {
	first := &endedError{reason: "run_ended"}
	s := &session{ws: wsPair(t), in: make(chan inbound), ended: first}
	if err := s.endAfterWrite(testkit.Context(t)); !errors.Is(err, first) {
		t.Errorf("got %v, want the first end", err)
	}
}
