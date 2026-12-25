from typing import Literal


Language = Literal["en-IN", "ta-IN", "hi-IN", "te-IN", "kn-IN", "ml-IN",
                   "bn-IN", "mr-IN", "gu-IN", "pa-IN", "od-IN"]

# Bulbul v4 Flash has no dedicated Malayalam or Odia persona. The
# language_code still controls the spoken language for those locales.
SPEAKERS = {
    "en-IN": "simran_en_customer",
    "ta-IN": "gokul_ta_narration",
    "hi-IN": "shubh_hi_ecomm",
    "te-IN": "kavitha_te_conversation",
    "kn-IN": "chaitra_kn_conversation",
    "ml-IN": "simran_en_customer",
    "bn-IN": "arnab_bn_conversation",
    "mr-IN": "ishita_mr_conversational",
    "gu-IN": "bhavik_gu_conversation",
    "pa-IN": "anand_pa_conversation",
    "od-IN": "simran_en_customer",
}


def dictate_language(language: Language) -> str:
    return "or-IN" if language == "od-IN" else language
