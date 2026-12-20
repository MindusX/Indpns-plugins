class StudioError(Exception):
    """Erreur destinée à être lue par le modèle : message clair, sans détail interne."""
    def __init__(self, message, code="invalid_input"):
        super().__init__(message)
        self.message = message
        self.code = code
