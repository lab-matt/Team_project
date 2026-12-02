# Planning

Put project notes, plans, and sketches in this folder.

## Recommended standalone app structure

Keep planning materials separate from the app source and its packaged builds. The current numbered folders can remain as project documentation and supporting material; add the app and packaging folders when implementation starts.

```text
Final_project/
├── 00_planning/          # Project notes and plans
├── 01_data/              # Sample audio/video and project data
├── 02_validation/        # Validation cases
├── 03_output/            # Screenshots and exported results
├── 04_look/              # Design guidelines and color choices
├── 05_assets/            # Design image, icons, and bundled visuals
├── app/                  # Application source code
├── packaging/            # macOS and Windows packaging configuration
├── pyproject.toml        # Python dependencies and project configuration
├── tests/                # Application tests
├── dist/                 # Built .app and .exe; keep generated builds git-ignored
├── README.md
└── spec.md
```

For this transcription app, keep the spider-web design and other runtime visuals in `05_assets/`, design notes in `04_look/`, sample audio or video in `01_data/`, and validation cases in `02_validation/`. Once the team chooses a language and framework, follow its conventions for source layout and dependency files (for example, a Python project may use `pyproject.toml`). The packaged app should find its runtime resources through its installation or bundled-resource path, not by relying on the project folder or current working directory.

Local speech models live under `05_assets/models/` but are excluded from Git due to their size. See that folder's README for download instructions. Never commit virtual environments, local model checkpoints, or authentication tokens.
