# FLAKE-IOS-SHARE-TAP iOS share test: a tap whose answer got lost

The job "apps (iOS, share)" failed on 2027-01-01 and twice on 2027-01-02 (pull request run
53235340167 and its rerun) at the tap on Share in Photos, with "ClientException: Connection closed
before full header was received". The view tree of each failure shows the share sheet, so the tap had
landed. XCUITest waits about 60 s for Photos to become idle after a tap, and the connection to the
automation server closes around that time. What keeps Photos busy is not known.

| No | Date | Ruling | Reason |
|---|---|---|---|
| FIST/1 | 2027-01-02 | In the walk through Photos and the share sheet, a tap whose connection closed before the answer counts as made. It is not repeated; the walk goes on with what the screen shows. Every other error of a tap stays a failure. | The next steps read the screen themselves, so a tap that did not land still fails the test there. A blind second tap could hit the share sheet instead of the Share button. |
