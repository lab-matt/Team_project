# JC Prompt Log

| Prompt | Entered by | What they asked | What changed | Worked |
|---|---|---|---|---|
| 1 | Jackson Cook | Create `jcprompts.md` for prompt updates. | Created this prompt log and recorded the request. No `spec.md` or validation cases were present in the checkout. | Yes |
| 2 | Jackson Cook | Confirm the setup. | Confirmed that `jcprompts.md` was created and recorded this request. | Yes |
| 3 | Jackson Cook | Pull the latest GitHub changes and summarize teammate changes since my last session. | Pulled and rebased onto `origin/main`, summarized Matthew McCombie's README and AI chat page design asset commits, and recorded this request. | Yes |
| 4 | Jackson Cook | Commit these changes and push them to GitHub. | Verified the worktree was already clean and synchronized, then recorded this request in the prompt log. | Yes |
| 5 | Jackson Cook | Ask whether any incongruent changes remain in the repository. | Checked the worktree and upstream branch: no staged, unstaged, or untracked changes were found, and `main` matches `origin/main`. | Yes |
| 6 | Jackson Cook | Pull the latest GitHub changes and summarize teammate changes since my last session. | Pulled the latest changes and summarized Benjamin Parker's Out of Scope edits and Matthew McCombie's page design and specification heading edits. | Yes |
| 7 | Jackson Cook | Pull the latest GitHub changes and summarize teammate changes since my last session. | Pulled the latest changes and summarized Matthew McCombie's standalone app specification update and Benjamin Parker's text-file output requirement. | Yes |
| 8 | Jackson Cook | Commit these changes and push them to GitHub. | Pulled the latest changes, preserved and committed the pending Users and Screens specification updates, and recorded this request. | Yes |
| 9 | Jackson Cook | Commit these changes and push them to GitHub. | Added the two new design mockups to the commit and recorded this request. | Yes |
| 10 | Jackson Cook | Can you use this picture when you design the webpage layout? Do I need to add any clarifications to `spec.md` so that this picture can be used correctly? | Corrected the spec to reference the layout sketch and clarified its intended layout and use as a wireframe. | Yes |
| 11 | Jackson Cook | Can you create a mockup of the webpage design based on what is currently in the spec.md? | Created a responsive, self-contained HTML mockup in `04_look/mockup.html` and recorded this request. | Yes |
| 12 | Jackson Cook | Commit these changes. | Confirmed the webpage mockup was already committed and pushed; recorded this request without adding the unrelated `.DS_Store` file. | Yes |
| 13 | Jackson Cook | Pull the latest GitHub changes and summarize teammate changes since my last session. | Pulled successfully; `origin/main` was already at the last-session commit, so there were no new teammate changes to summarize. | Yes |
| 14 | Jackson Cook | Commit these changes and push them to GitHub. | Integrated the upstream specification rewrite, retained the grid-paper clarification, included the requested mockup deletion, and recorded this request. | Yes |
| 15 | Jackson Cook | For this project, would it work to store the previous transcriptions as SRT files after they have been transcribed all in a specific folder on the app user's computer? | Explained that local SRT storage works for timed transcript captions, with limitations for summaries and full result history; made no specification changes. | Yes |
| 16 | Jackson Cook | Pull and commit changes and summarize what my team members have done; tell me how to update `spec.md` for SRT storage. | Pulled and summarized Matthew McCombie's screen-specification and prompt-log updates, committed the pending theme choices, and described a spec approach that keeps full results local with SRT as a timed-transcript format. | Yes |
| 17 | Jackson Cook | Add the SRT specification changes, including post-transcription speaker naming and editing transcripts in history, after asking for confirmation. | Added confirmed requirements for local SRT storage, editable speaker names and history transcripts, separate result records, and validation; preserved the plain-text export and original transcript. | Yes |
| 18 | Jackson Cook | Pull and summarize changes my teammates made. | Pulled Benjamin Parker's John Venn validation audio and transcript fixtures and recorded this request. | Yes |
| 19 | Jackson Cook | Read `spec.md` again without building anything; list ambiguities, missing or inconsistent requirements, and difficult implementation areas, considering Python Whisper. | Reviewed the spec and validation fixtures against the planned Whisper-based pipeline; made no product or implementation changes. | Yes |

