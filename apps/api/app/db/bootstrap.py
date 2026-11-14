"""Reference data every installation needs. Contains NO villages, leaders, employees or photographs."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.entities import ComplaintCategory

DEFAULT_CATEGORIES = [
    ("WATER_SUPPLY", "Water supply", "ನೀರು ಸರಬರಾಜು", "पानी की आपूर्ति", "No water, tap leaks, pipeline bursts, pump failure"),
    ("DRAINAGE_SEWAGE", "Drainage and sewage", "ಚರಂಡಿ ಮತ್ತು ಒಳಚರಂಡಿ", "नाली और सीवेज", "Blocked drains, overflowing sewage"),
    ("ROADS", "Road damage", "ರಸ್ತೆ ಹಾನಿ", "सड़क की क्षति", "Potholes, broken roads, damaged culverts, waterlogged roads"),
    ("STREET_LIGHTING", "Streetlight problems", "ಬೀದಿ ದೀಪ ಸಮಸ್ಯೆ", "स्ट्रीट लाइट की समस्या", "Street lights not working, dark streets, broken poles"),
    ("WASTE_MANAGEMENT", "Garbage collection", "ಕಸ ಸಂಗ್ರಹಣೆ", "कचरा संग्रहण", "Garbage not collected, overflowing dustbins"),
    ("PUBLIC_HEALTH_SANITATION", "Public sanitation", "ಸಾರ್ವಜನಿಕ ನೈರ್ಮಲ್ಯ", "सार्वजनिक स्वच्छता", "Mosquitoes, foul smell, public toilets"),
    ("PUBLIC_ASSETS", "Public infrastructure", "ಸಾರ್ವಜನಿಕ ಮೂಲಸೌಕರ್ಯ", "सार्वजनिक बुनियादी ढांचा", "Anganwadi, community hall, handpump, Panchayat buildings"),
    ("CERTIFICATES_SERVICES", "Certificates and services", "ಪ್ರಮಾಣ ಪತ್ರ ಮತ್ತು ಸೇವೆಗಳು", "प्रमाण पत्र और सेवाएं", "Birth/death/caste/income certificate, ration card, pension delays"),
    ("OTHER", "Other civic complaints", "ಇತರ ನಾಗರಿಕ ದೂರುಗಳು", "अन्य नागरिक शिकायतें", "Anything not covered above"),
]


async def ensure_reference_data(db: AsyncSession):
    existing = {c.code for c in (await db.execute(select(ComplaintCategory))).scalars().all()}
    if existing:
        return  # administrators own the list after first install
    for i, (code, en, kn, hi, desc) in enumerate(DEFAULT_CATEGORIES):
        db.add(ComplaintCategory(code=code, name_en=en, name_kn=kn, name_hi=hi, description=desc, sort_order=i))
    await db.commit()
