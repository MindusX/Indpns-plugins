# Compatible Hugging Face Spaces (Docker) et tout hébergeur Docker.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 MPLBACKEND=Agg HOME=/home/user MPLCONFIGDIR=/tmp/mpl \
    STORAGE_DIR=/tmp/files PORT=7860
# HF Spaces exécute le conteneur avec l'utilisateur 1000
RUN useradd -m -u 1000 user
WORKDIR /home/user/app
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=user . .
USER user
EXPOSE 7860
CMD ["sh","-c","gunicorn wsgi:app -b 0.0.0.0:${PORT} --workers 2 --threads 4 --timeout 120"]
