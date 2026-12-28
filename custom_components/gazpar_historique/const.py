from datetime import timedelta

DOMAIN = "gazpar_historique"
CHECK_INTERVAL = timedelta(minutes=5)
# Prix officiel : une lecture par jour, un nouvel essai après une heure en cas d'échec.
PRICE_INTERVAL = timedelta(days=1)
PRICE_RETRY = timedelta(hours=1)
CONF_AUTO = "auto"
CONF_CATEGORY = "category"
CONF_DISCOUNT = "discount"
# Nom des catégories de client dans le fichier de la CRE.
CATEGORIES = {"cooking": "Cuisson/eau chaude", "heating": "Chauffage"}
DEFAULT_CATEGORY = "cooking"
