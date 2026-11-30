"""The demo shop's inventory. Prices are illustrative and expressed in rupees."""

import unicodedata

# Variant, name, pack, price, search aliases.
_ROWS = [
    ("z_milk_toned_1l", "Amul Taaza Toned Fresh Milk", "1 L", 54, "doodh dudh दूध દૂધ பால் పాలు দুধ ಹಾಲು പാൽ"),
    ("z_eggs_6pk", "Eggoz Farm Fresh White Eggs - Pack of 6", "6 pcs", 58, "egg anda ande अंडे अंडा முட்டை ডিম"),
    ("z_bread_brown_400g", "English Oven 100% Whole Wheat Brown Bread", "400 g", 45, "double roti ब्रेड पाव"),
    ("z_butter_100g", "Amul Pasteurised Butter", "100 g", 56, "makhan makkhan मक्खन लोणी"),
    ("z_atta_5kg", "Aashirvaad Superior MP Sharbati Whole Wheat Atta", "5 kg", 275, "flour aata आटा पीठ மாவு"),
    ("z_rice", "Basmati Rice", "1 kg", 95, "chawal चावल तांदूळ அரிசி బియ్యం চাল ಅಕ್ಕಿ അരി"),
    ("z_dal", "Toor Dal", "1 kg", 145, "lentils arhar daal दाल अरहर तूर பருப்பு పప్పు ডাল"),
    ("z_moong", "Moong Dal", "500 g", 68, "mung मूंग मूँग"),
    ("z_chana", "Kabuli Chickpeas", "500 g", 62, "chana chole चना छोले"),
    ("z_sugar", "White Sugar", "1 kg", 48, "chini cheeni चीनी साखर சர்க்கரை চিনি"),
    ("z_salt", "Iodised Salt", "1 kg", 28, "namak नमक मीठ உப்பு ఉప్పు লবণ"),
    ("z_oil", "Sunflower Cooking Oil", "1 L", 135, "tel तेल எண்ணெய் నూనె তেল"),
    ("z_ghee", "Pure Cow Ghee", "500 ml", 310, "ghi घी तूप நெய்"),
    ("z_paneer", "Fresh Paneer", "200 g", 85, "cottage cheese पनीर"),
    ("z_curd", "Plain Curd", "400 g", 35, "yogurt yoghurt dahi दही தயிர் పెరుగు দই"),
    ("z_potato", "Potatoes", "1 kg", 32, "potato aloo alu आलू बटाटा உருளைக்கிழங்கு আলু"),
    ("z_onion", "Onions", "1 kg", 38, "onion pyaz pyaaz प्याज प्याज़ कांदा வெங்காயம் পেঁয়াজ"),
    ("z_tomato", "Tomatoes", "500 g", 24, "tomato tamatar टमाटर தக்காளி টমেটো"),
    ("z_carrot", "Carrots", "500 g", 32, "carrot gajar गाजर"),
    ("z_spinach", "Fresh Spinach", "1 bunch", 22, "palak पालक கீரை"),
    ("z_peas", "Green Peas", "500 g", 65, "matar मटर"),
    ("z_cucumber", "Cucumbers", "500 g", 28, "cucumber kheera खीरा काकडी"),
    ("z_ginger", "Fresh Ginger", "100 g", 16, "adrak अदरक आले இஞ்சி"),
    ("z_garlic", "Garlic", "100 g", 22, "lahsun लहसुन பூண்டு"),
    ("z_banana", "Bananas", "6 pcs", 42, "banana kela kele केला केले வாழைப்பழம் అరటి কলা"),
    ("z_apple", "Apples", "4 pcs", 115, "apple seb सेब सफरचंद আপেল"),
    ("z_lemon", "Lemons", "4 pcs", 20, "lemon nimbu नींबू लिंबू"),
    ("z_tea", "Black Tea", "250 g", 110, "chai चाय चहा தேநீர் চা"),
    ("z_coffee", "Instant Coffee", "50 g", 145, "कॉफी காபி"),
    ("z_poha", "Flattened Rice Poha", "500 g", 38, "aval pohe पोहा पोहे अवल"),
    ("z_oats", "Rolled Oats", "500 g", 88, "oat ओट्स"),
    ("z_biscuit", "Marie Biscuits", "250 g", 35, "biscuit cookies बिस्कुट"),
    ("z_noodles", "Masala Noodles", "140 g", 28, "noodle maggi नूडल्स"),
    ("z_jeera", "Cumin Seeds", "100 g", 48, "jeera jira जीरा जिरे"),
    ("z_haldi", "Turmeric Powder", "100 g", 28, "haldi हल्दी हळद மஞ்சள்"),
    ("z_soap", "Bath Soap", "125 g", 42, "sabun साबुन சோப்பு"),
    ("z_toothpaste", "Mint Toothpaste", "150 g", 75, "tooth paste टूथपेस्ट"),
    ("z_detergent", "Laundry Detergent", "1 kg", 98, "washing powder detergent डिटर्जेंट"),
    ("z_dishwash", "Dishwashing Liquid", "500 ml", 85, "dishwash बर्तन"),
    ("z_tissue", "Paper Tissues", "100 pulls", 55, "tissue napkins टिशू"),
]

CATALOG = {
    variant: dict(product_id=variant, productVariantId=variant, name=name, pack_size=pack,
                  price=price, mrp=price, is_available=True, image_url=None, eta_minutes=10)
    for variant, name, pack, price, _ in _ROWS
}


# Keep the original five product cards compatible with saved baskets and catalog clients.
_IMAGE_BASE = "https://cdn.zeptonow.com/production/ik-seo/tr:w-200,h-200,cm-pad_resize/catalog/"
for variant, image, mrp, category in (
    ("z_milk_toned_1l", "amul_milk.jpg", 54, "Dairy, Bread & Eggs"),
    ("z_eggs_6pk", "eggoz_6.jpg", 65, "Dairy, Bread & Eggs"),
    ("z_bread_brown_400g", "brown_bread.jpg", 50, "Bakery & Breads"),
    ("z_butter_100g", "amul_butter.jpg", 60, "Dairy & Milk Products"),
    ("z_atta_5kg", "aashirvaad_atta.jpg", 310, "Atta, Rice & Dal"),
):
    CATALOG[variant].update(image_url=_IMAGE_BASE + image, mrp=mrp, category=category)


def _words(text: str) -> set[str]:
    text = unicodedata.normalize("NFKC", text).casefold()
    return set("".join(" " if unicodedata.category(ch).startswith("P") else ch for ch in text).split())


_KEYWORDS = {variant: _words(f"{name} {aliases}") for variant, name, _, _, aliases in _ROWS}


def search_catalog(query: str, limit: int) -> list[dict]:
    words = _words(query) - {"of", "a", "an", "the", "and", "to", "in", "some", "pack", "please"}
    if not words or words <= {"groceries", "grocery"}:
        return list(CATALOG.values())[:limit]
    scores = {key: len(words & terms) for key, terms in _KEYWORDS.items()}
    return [CATALOG[key] for key in sorted(scores, key=scores.get, reverse=True) if scores[key]][:limit]
