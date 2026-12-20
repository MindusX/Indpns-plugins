# File Studio — donnez à vos modèles d'IA le pouvoir de créer de vrais fichiers

Les IA écrivent du texte ; les entreprises ont besoin de **fichiers** : devis PDF, contrat Word, budget Excel avec formules, présentation PowerPoint, graphique.
File Studio est un plugin auto-hébergé qui permet à **n'importe quel modèle ou agent** de créer et lire ces fichiers, par trois portes :

- **Serveur MCP (stdio)** : Claude Desktop, Cursor et tout client MCP.
- **API HTTP + MCP en HTTP** (`POST /tools/<outil>`, `POST /mcp`) avec clé Bearer : agents, code maison, autres modèles (format function-calling OpenAI sur `/manifest.json`, OpenAPI sur `/openapi.json`).
- **Adaptateur en process** (`mindus/`) : prêt pour le format d'outils de Mindus Forge (voir `INTEGRATION_MINDUS.md`).

## 8 outils
`create_document` (PDF/DOCX/HTML/MD depuis du Markdown : tableaux, listes, code, graphiques intégrés) · `create_spreadsheet` (XLSX avec vraies formules, ou CSV) ·
`create_presentation` (PPTX 16:9, notes, images) · `create_chart` (barres, lignes, camembert, nuage de points) · `read_file` (PDF, DOCX, XLSX, PPTX, CSV, texte) · `list_files` · `get_file_link` · `delete_file`.

## Sécurité
Stockage privé par clé, identifiants aléatoires, liens signés qui expirent (24 h par défaut), quotas, limitation de débit ; aucun téléchargement distant (pas de SSRF) ;
formules Excel dangereuses bloquées, injection CSV neutralisée ; texte extrait signalé comme donnée non fiable ; le serveur refuse tout tant que `API_KEYS` n'est pas défini.

## Démarrage
Voir README.md (commandes identiques). Déploiement : `Dockerfile` et `render.yaml` fournis. Variables : `.env.example`. Tests : `pytest` (35 tests).

## Limites honnêtes
- Les connecteurs distants de claude.ai exigent OAuth : non inclus (clé Bearer à la place ; stdio fonctionne avec Claude Desktop).
- Stockage sur disque local : sur Render gratuit, les fichiers disparaissent au redéploiement. Utilisez un disque ou S3 pour du durable.
- Mise en page PDF simple et propre, pas de modèles personnalisés ; les formules sont calculées à l'ouverture dans Excel ; pas d'OCR.
