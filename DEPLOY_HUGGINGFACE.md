# Deploy on Hugging Face Spaces / Déployer sur Hugging Face (≈10 min)

## FR
1. **Créez le Space** : huggingface.co → New Space → nom `file-studio` → SDK **Docker** (vide / Blank) → visibilité **Public** (les liens de téléchargement doivent être joignables ; l'API reste protégée par clé).
2. **Envoyez les fichiers** : décompressez le zip, puis déposez **tout le contenu du dossier `filestudio-plugin/`** à la racine du Space (bouton *Files → Add file → Upload*, ou `git push`). Le `README.md` contient déjà l'en-tête Hugging Face (`sdk: docker`, `app_port: 7860`).
3. **Secrets** (Space → *Settings → Variables and secrets*) :
   | Type | Nom | Valeur |
   |---|---|---|
   | Secret | `API_KEYS` | `mindus:UNE_CLE_LONGUE` (générez-la : `python -c "import secrets;print(secrets.token_urlsafe(32))"`) |
   | Secret | `SIGNING_SECRET` | une autre chaîne longue et aléatoire, gardez-la stable |
   | Variable | `PUBLIC_URL` | `https://<votre-compte>-file-studio.hf.space` (sans `/` final) |
   Pour plusieurs clients : `mindus:CLE1,client2:CLE2`.
4. **Attendez le build** (2–4 min, statut *Running*), puis testez : ouvrez `https://<compte>-file-studio.hf.space/healthz` → `{"status":"ok"}`.
5. **Monitoring** : ajoutez cette même adresse `/healthz` à votre plateforme de monitoring (toutes les 5 min) : le Space ne s'endort plus.
6. **Test d'un outil** :
```
curl -X POST https://<compte>-file-studio.hf.space/tools/create_document \
  -H "Authorization: Bearer <CLE>" -H "Content-Type: application/json" \
  -d '{"title":"Test","content":"# Ça marche"}'
```
   Ouvrez le `download_url` renvoyé : le PDF se télécharge.
7. **Plus tard, côté Mindus Forge** (rien à faire maintenant) : copiez `filestudio/`, `mindus/filestudio_tools.py` et `mindus/filestudio_remote.py` à côté de `chat_tools.py`, branchez `filestudio_remote` comme dans `INTEGRATION_MINDUS.md` (en remplaçant `filestudio_tools`), et ajoutez dans les variables Render de Mindus : `FILESTUDIO_URL`, `FILESTUDIO_KEY` (= la clé `mindus`), `PUBLIC_URL`. Si le Space ne répond pas, Mindus génère le fichier lui-même (secours local, facultatif).

Notes : ne mettez jamais la clé dans le code ni dans un dépôt public. Les fichiers sont dans `/tmp` (effacés au redémarrage, de toute façon supprimés après 24 h). Les clients de Mindus sont isolés les uns des autres grâce à l'en-tête `X-End-User` envoyé automatiquement.

## EN
1. New Space → SDK **Docker** → Public. 2. Upload the whole content of `filestudio-plugin/` at the Space root (README.md already carries the HF header). 3. Secrets: `API_KEYS` (`mindus:LONG_KEY`), `SIGNING_SECRET`; variable `PUBLIC_URL=https://<account>-file-studio.hf.space`. 4. Check `/healthz`. 5. Point your uptime monitor at `/healthz` every 5 min. 6. Later, in Mindus: use `mindus/filestudio_remote.py` with env `FILESTUDIO_URL`, `FILESTUDIO_KEY` (optional local fallback if `filestudio/` is present).
