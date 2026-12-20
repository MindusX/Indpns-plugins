# Integration into Mindus Forge (3 steps) / Intégration dans Mindus Forge

1. **Copy** the `filestudio/` folder and `mindus/filestudio_tools.py` next to `chat_tools.py`. Add to Mindus `requirements.txt`:
   `reportlab`, `python-pptx`, `openpyxl`, `matplotlib`, `pypdf` (python-docx is already there).
   Environment: `PUBLIC_URL=https://<your-mindus-domain>`; optional `FILESTUDIO_DIR` (default `/tmp/filestudio`, wiped on free Render redeploys — files expire after 24 h anyway).

2. **Plug the tools** in `chat_tools.py` (same pattern as `_web_tools()` / `_app_tools()`):

```python
import filestudio_tools as _fs

def _file_tools():            # add to the list built by the aggregator
    return _fs.tools_definition()

# in the tools list:   _repo_tools() + _platform_tools() + _web_tools() + _app_tools() + _file_tools()

# in the dispatcher, next to the other tool-name branches:
if tool_name in _fs.TOOL_NAMES:
    return _fs.execute(tool_name, args, user_id, user_message)
```
   Optionally append `_fs.capabilities_notice()` to the notice built in `chat_engine.py` (`capabilities_notice()`).

3. **Register the download route** where the Flask app is created: `_fs.register_download_route(app)`.

Files are private per Mindus user (`mindus-<user_id>`), links are HMAC-signed and expire. Set a stable `SIGNING_SECRET` env var.
Test it: ask Mindus "Make me a PDF report with a chart of ..." and check that a download link comes back.
*Not tested inside a live Mindus instance (only against the Mindus tool format) — test in staging first.*

---
## FR
1. Copiez le dossier `filestudio/` et `mindus/filestudio_tools.py` à côté de `chat_tools.py`. Ajoutez au `requirements.txt` de Mindus : `reportlab`, `python-pptx`, `openpyxl`, `matplotlib`, `pypdf`. Variable : `PUBLIC_URL=https://<votre-domaine-mindus>` (et `SIGNING_SECRET` stable).
2. Dans `chat_tools.py`, ajoutez `_file_tools()` à la liste des outils et la branche `if tool_name in _fs.TOOL_NAMES: return _fs.execute(...)` (code ci-dessus).
3. Appelez `_fs.register_download_route(app)` à la création de l'app Flask.

Les fichiers sont privés par utilisateur, les liens sont signés et expirent. À tester d'abord en préproduction (non testé sur une vraie instance Mindus).

---
## Mode Space distant / Remote Space mode
Pour utiliser le Space Hugging Face au lieu du traitement local, importez `filestudio_remote as _fs` (au lieu de `filestudio_tools`) à l'étape 2. Variables Mindus : `FILESTUDIO_URL`, `FILESTUDIO_KEY`, optionnel `FILESTUDIO_TIMEOUT`. Voir `DEPLOY_HUGGINGFACE.md`.
Les fichiers créés par le Space sont lisibles seulement par le Space (même `file_id`) ; ceux du secours local seulement en local.
