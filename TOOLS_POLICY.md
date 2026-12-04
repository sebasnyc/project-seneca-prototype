# Native tool permission model — prototype 0.6

The user explicitly requested the next roadmap step while deferring hardware/model testing. This implements a small Phase 6 tool set with per-action native approval. It is not unrestricted computer control or a certification of a threat model.

| Capability | Authority and boundary | Effect |
| --- | --- | --- |
| Selected text read | Native picker, metadata check, explicit Read review; one-use immutable plan | Read one bounded ordinary local UTF-8 file into memory |
| Add snapshot to draft | Visible snapshot and user button; combined-draft budget | Copy reviewed text; no file access or network request |
| New note | User-edited text, native destination picker, exact contents/path review; one-use immutable plan | Atomic no-clobber publication of one new local .txt/.md file |
| Calculator request | Native fixed system path and exact action review; no arguments; one-use plan | Request Windows Calculator process start, without claiming a visible window |

There are no other tool actions. Tool access is absent from the WebChannel and model protocol. Assistant answers, files and transcripts remain untrusted study content; none is parsed into commands, paths, tool calls or approval signals. File contents enter model context only through a separate explicit draft Add/Send path, with the existing cloud preview.

`ApprovalGate` stores an exact frozen plan behind a single-use random capability. Changing a target/content or replaying/revoking a capability prevents execution. Native review creates the capability only after explicit acceptance and verifies that the window/session was not closed or cancelled during review.

File I/O is bounded and runs on a worker so the UI remains cancellable. POSIX directory components are walked using anchored directory descriptors with no-follow opens. Windows directory ancestors are opened as directories without delete-sharing, and reparse/offline attributes are refused; selected reads use a no-reparse file handle. Execution rechecks the approved file/folder identity. Save publication creates a new name atomically, and cannot replace an occupied destination. Calculator's production launcher recomputes the system path and rejects a different program; it never uses a shell or input-derived arguments.

Pending operations receive cancellation requests and check before publication/launch. Already committed effects are reported truthfully rather than treated as rolled back. Session activity is bounded to 200 metadata-only records, with no automatic persistence or provider/renderer access. Notes saved by explicit approval are the only new persistent user artifact.

The boundaries target accidental overreach, untrusted text, unsafe paths, approval replay/mutation, file replacement/overwrite and misleading success/cancellation states. They do not make the Python process an OS security sandbox, guarantee resistance to a malicious process with the same user's full privileges, or validate filesystem/API behavior not yet exercised on Windows. The permission model and native Windows behavior remain review/acceptance items before release.
