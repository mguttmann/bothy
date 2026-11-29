// SPDX-License-Identifier: Apache-2.0

package app

// Followups returns the follow-up service of the use cases for the tests; nil without a follow-up
// repository.
func (s *Service) Followups() *Followups { return s.fu }
