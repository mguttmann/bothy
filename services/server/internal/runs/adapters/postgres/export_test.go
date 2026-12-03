// SPDX-License-Identifier: Apache-2.0

package postgres

// SetExportPage sets the page size of the keyset reads of PersonalData.Export, so a test reaches
// several pages with a few rows.
func SetExportPage(p *PersonalData, n int) { p.page = n }
