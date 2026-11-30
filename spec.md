# 

## Purpose
Provide a simple standalone app for a user to record or upload an audio or video file, which will be transcribed and summarized.
-can identify different speakers

## Inputs
- Audio or video file or live recording
- Supported upload formats: WAV, MP3, M4A, MP4, and MOV.
- Options for 
  * Manual text input
  * Whether to summarize
  * How much to retouch/revise 
- Diarization
- Transcription model selection
- Dropdown button to then display color examples for color scheme of web page display
## Calculations
None

## Outputs
- The user can choose a text file where the transcription and summary information will be stored.

## Look and feel
Toggle Slider for "Summarize" and "Retouch/Revise" options.
Slider for "Retouch/Revise" option to select the level of retouching/revision desired.
Location for past transcriptions and summaries to be displayed.
Web-and-spider visual during recording: the spider web oscillates with the user's voice while spiders appear and collect it.

## Initial page design
- Use [initial_page_designscheme.png](./05_assets/initial_page_designscheme.png) as a low-fidelity layout wireframe. Recreate its layout in the webpage rather than using the photographed sketch as a background.
- Keep past transcriptions and summaries in a panel on the left, recording near the center, file upload directly below recording, and theme selection in the upper-right.
- Place the spider-web visual behind the central actions without obscuring controls or text, and adapt the layout to the available viewport.
- When recording begins, show that the user's voice is being captured.
- During recording, the spider web oscillates as the person talks, and spiders appear to collect the voice.

![Initial page design wireframe](./05_assets/initial_page_designscheme.png)

## Error handling
- If microphone permission is denied, explain how to enable microphone access and provide the option to upload an audio or video file instead.
- If a selected file is unsupported, empty, or corrupted, display a clear error message and allow the user to choose another file.

## Validation


## Out of scope
English only—no other languages.
Text-to-speech; the app will not read text aloud.
A general-purpose speech-to-text app beyond this project's core audio/video transcription workflow.
Cloud accounts, cloud synchronization, and multi-user collaboration.
Training or fine-tuning custom transcription models.
Integrations with external storage, meeting, or productivity services.


## Users
The user will need no extensive background with the inner workings of AI models.
-English speakers
-Access to the standalone app
-Windows users
-macOS users

## Screens
-Webpage with logo to record audio in center of page
-Option to upload files in center of page
-Color theme selection in top right corner
-Spider web behind inputs  - with spiders on it (quantity of spiders increases based on volume of voice)
## Platform & Structure
Standalone app 

### Files
