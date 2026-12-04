# Study tools — prototype 0.6

Open **Settings → Open Study → Tools…**. These are user-operated tools. Model replies, imported files and voice transcripts cannot invoke them or supply executable commands. Tools need no AI provider and make no network requests.

## Read selected study text

1. In **Study file**, choose one local UTF-8 `.txt` or `.md` file.
2. Review its exact path, action and size; choose **Read this file**. Cancel submits no read. Before approval Seneca checks file metadata only.
3. The read-only snapshot appears in Tools. Review it, then choose **Add this snapshot to the Study draft** if you want to use it with the tutor.
4. Review/edit the draft and press Send yourself. Cloud tutoring retains its separate exact-text preview. The native source path is not automatically included; only the selected filename and text enter the draft.

Read limits are 64 KiB and 8,000 characters. The combined draft must also fit 8,000 characters. Oversized, binary, non-UTF-8, changed or unsupported files are refused without silent truncation. Only the chosen file is read; there is no folder scan, PDF/DOCX extraction or background indexing. A snapshot is the already-read text you see, not a live file connection.

## Create a new note

In **Notes**, write/paste notes or choose **Use the latest tutor reply**. Edit them, choose **Save as a new note…**, then review the exact destination and contents. **Create this note** writes UTF-8 text to a new `.txt`/`.md` file, up to 64 KiB. Existing files are never overwritten, even if another program creates the destination after review.

The reviewed text is an immutable snapshot: editing a draft or receiving another answer cannot change an approved action. Temporary data is written in the selected folder and published without replacing a destination; normal cancellation/error removes the temporary file. An abrupt process/OS crash can leave an unpublished `.seneca-…tmp` file; it does not turn an existing note into an overwrite target.

Notes in the editor remain in memory during the app session, including when Tools/Study closes or New chat clears the conversation. Save only when you explicitly choose to. Quitting clears the editor's memory; only notes you approved saving remain on disk.

## Windows Calculator

The **Calculator** tab offers exactly one app action: a reviewed, argument-free request to launch the system Windows Calculator. There is no arbitrary executable picker, shell, command field, voice action or control of another app. The action is disabled outside Windows.

The activity result says **Launch requested** when Windows accepts process creation; it does not claim that the Calculator window appeared. Review Cancel prevents a launch. After Windows accepts it, closing Calculator is your action—Seneca does not kill or control it.

## Cancellation and activity

Each submitted file/app action needs one fresh approval for that exact immutable action. It cannot be reused or changed after review. **Cancel pending action**, closing Tools/Study, New chat or quitting revoke pending approvals and request worker cancellation. A running save checks cancellation before publishing. Cancel cannot undo a save already published or an app launch already accepted. The actual completion result wins over a late cancel request; no undo is implied.

Closing Tools discards the source-file snapshot, leaving the Study draft and note editor intact. Reads already completed before cancellation are logged as completed/discarded, not falsely described as never read. Tools does not automatically open a hidden window when a worker completes.

**Activity** retains the last 200 events in memory, with elapsed session time, action, selected path/app, result and short detail. It contains no file contents, note text, provider keys or audio, is not sent to models, and is not written to an audit file. Quitting clears it. This is an inspectable session log, not a durable compliance/audit system.

## Limits

Choose ordinary local files/folders. Symbolic links, junctions/reparse points, offline/cloud placeholders, device/stream paths, UNC paths and mapped network drives are unsupported. Windows system folders are outside this study-tool scope. File types and limits are enforced at execution, and changed inputs/folders require a new selection/review. Ordinary hard-linked input files are still regular selected files; these tools do not recursively inspect links or directories.

Tests here performed real reads/saves only in disposable local fixture directories. Calculator approval/dispatch used a labeled launcher fixture; the real Windows Calculator launch and Windows-specific directory/file guards still need target-machine checks. Voice hardware, recognizer accuracy and real-model tutoring quality remain pending as requested.
