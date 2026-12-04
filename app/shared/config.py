# Global Variables
from dotenv import load_dotenv
import os

load_dotenv()

VARIABLES = {
    "USER_ACTIVATION_DELAY_MIN": int(os.getenv("USER_ACTIVATION_DELAY_MIN", 1)),
    "MAX_NUMBER_OF_FAILED_LOGIN_ATTEMPTS": int(os.getenv("MAX_NUMBER_OF_FAILED_LOGIN_ATTEMPTS", 3)),
    "NEW_USER_OTP_EXPIRE_TIME": int(os.getenv("NEW_USER_OTP_EXPIRE_TIME", 600)),
    "PASSWORD_RESET_LINK_TIME": 600,
    
    "ORDER_BY": os.getenv("ORDER_BY", "order_by"),
    "SEARCH_BY": os.getenv("SEARCH_BY", "search"),
    
    # # Pagination
    "PAGE": os.getenv("PAGE", "page"),
    "PER_PAGE": os.getenv("PER_PAGE", "per_page"),
    "DEFAULT_PAGE": int(os.getenv("DEFAULT_PAGE", 1)),
    "DEFAULT_PER_PAGE": int(os.getenv("DEFAULT_PER_PAGE", 10)),
    
    # # Business listing filtersets
    "CATEGORY" : {
        "Office": [],
        "Industrial": [
            "Flex",
            "Distribution",
            "Manufacturing",
            "R&D",
            "Refrigeration/Cold Storage",
            "Service",
            "Showroom",
            "Truck Terminal"
        ],
        "Retail": [],
        "Restaurant": [],
        "Shopping Centre": [],
        "Multifamily": [],
        "Speciality": [],
        "Health Care": []
    },
    
    # # Geohash Constants
    "DEFAULT_RADIUS": int(os.getenv("DEFAULT_RADIUS", 5)),
    "DEFAULT_PRECISION": int(os.getenv("DEFAULT_PRECISION", 9)),
    "MAX_RADIUS": 30,
    
    "HOST": os.getenv("HOST", "http://localhost:3000"),
    "ADMIN_HOST": os.getenv("ADMIN_HOST", "http://localhost:3000")
}