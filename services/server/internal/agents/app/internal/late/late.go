// SPDX-License-Identifier: Apache-2.0

// Package late is the one way the use cases of the agents module take a collaborator that exists
// only after them in the start (V3-74): the publisher and the consumer feed of the gateway, the
// readiness port of chat, the wait reasons of runs and the relay of the interview. A Port is safe
// for concurrent use; Check names every port that is still unbound, so the start fails on a
// missing binding instead of a request answering internal_error.
//
// Example:
//
//	pub := late.New[eventlog.EphemeralPublisher]("agents presence publisher")
//	pub.Bind(hub)
//	if p, ok := pub.Get(); ok { ... }
//	err := late.Check(pub, feed)
package late

import (
	"errors"
	"strings"
	"sync/atomic"
)

// Port holds one collaborator of type T bound after construction.
type Port[T any] struct {
	name string
	v    atomic.Pointer[T]
}

// New returns an unbound port; name names it in the error of Check.
func New[T any](name string) *Port[T] { return &Port[T]{name: name} }

// Bind binds v; a nil interface value leaves the port unbound.
func (p *Port[T]) Bind(v T) {
	if any(v) == nil {
		p.v.Store(nil)
		return
	}
	p.v.Store(&v)
}

// Get returns the bound collaborator; ok is false while the port is unbound.
func (p *Port[T]) Get() (v T, ok bool) {
	if x := p.v.Load(); x != nil {
		return *x, true
	}
	return v, false
}

// Name returns the name of the port.
func (p *Port[T]) Name() string { return p.name }

// Bound reports whether a collaborator is bound.
func (p *Port[T]) Bound() bool { return p.v.Load() != nil }

// Binding is a port as Check sees it.
type Binding interface {
	Name() string
	Bound() bool
}

// Check returns an error naming every unbound port of list, nil when all are bound.
func Check(list ...Binding) error {
	var missing []string
	for _, b := range list {
		if !b.Bound() {
			missing = append(missing, b.Name())
		}
	}
	if len(missing) == 0 {
		return nil
	}
	return errors.New("agents: not bound at start: " + strings.Join(missing, ", "))
}
