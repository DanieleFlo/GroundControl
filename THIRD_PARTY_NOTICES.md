# Third-party notices

GroundControl is released under the [MIT License](LICENSE). The software below keeps its own license.

## Included in this repository

### elkjs 0.12.2

- File: `src/groundcontrol/dashboard/assets/js/vendor/elk.bundled.js`, an unmodified copy of `lib/elk.bundled.js` from the npm package.
- Purpose: layout of the Project Flows diagrams.
- Copyright: Kiel University and others.
- License: `EPL-2.0 OR GPL-3.0-or-later`. GroundControl distributes it under the Eclipse Public License 2.0. The full text is in [`ELKJS_LICENSE.txt`](src/groundcontrol/dashboard/assets/js/vendor/ELKJS_LICENSE.txt).
- Source code: <https://github.com/kieler/elkjs/tree/0.12.2> and <https://github.com/eclipse-elk/elk>.

The MIT License of GroundControl does not apply to this file. If you redistribute GroundControl, keep this notice and the license text.

## Installed as dependencies

These packages are not in this repository. `pip` downloads them with their own licenses.

| Package | Used for | License |
|---|---|---|
| [Pydantic](https://github.com/pydantic/pydantic) | data models | MIT |
| [Typer](https://github.com/fastapi/typer) | command line | MIT |
| [NiceGUI](https://github.com/zauberzeug/nicegui) (`ui` extra) | dashboard | MIT |
| [Transformers](https://github.com/huggingface/transformers) (`local` extra) | local embeddings | Apache-2.0 |
| [PyTorch](https://github.com/pytorch/pytorch) (`local` extra) | local embeddings | BSD-3-Clause |
| [Google Gen AI SDK](https://github.com/googleapis/python-genai) (`rag` extra) | embeddings | Apache-2.0 |

With the `local` extra, GroundControl downloads the weights of [EmbeddingGemma 2](https://huggingface.co/google/embeddinggemma-2) (Apache-2.0) from Hugging Face.

[Lean 4](https://github.com/leanprover/lean4) (Apache-2.0) is an optional external tool that you install separately.
