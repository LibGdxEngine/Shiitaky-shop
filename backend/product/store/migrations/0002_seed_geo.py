"""
Seeds the sign-up and checkout geo data: Egypt (active) with its 27 governorates as cities,
plus six Gulf countries (inactive until the shop ships there) with their main cities.

Sources:
- Egyptian governorates: ISO 3166-2:EG (27 subdivision codes, current since the 2011
  dissolution of Helwan and 6th of October), with Arabic names as used by CAPMAS
  (Central Agency for Public Mobilization and Statistics) governorate listings.
- Dial codes: ITU-T E.164 country codes. Mobile patterns: national numbering plans
  (local format as typed by customers), kept admin-editable in Country.mobile_pattern.

Admins extend or deactivate any of this from the Countries admin; re-running is idempotent.
"""

from django.db import migrations

# (ISO 3166-2 code, Arabic name, English name)
EGYPT_GOVERNORATES = [
    ('EG-C', 'القاهرة', 'Cairo'),
    ('EG-GZ', 'الجيزة', 'Giza'),
    ('EG-ALX', 'الإسكندرية', 'Alexandria'),
    ('EG-KB', 'القليوبية', 'Qalyubia'),
    ('EG-DK', 'الدقهلية', 'Dakahlia'),
    ('EG-SHR', 'الشرقية', 'Sharqia'),
    ('EG-GH', 'الغربية', 'Gharbia'),
    ('EG-MNF', 'المنوفية', 'Monufia'),
    ('EG-BH', 'البحيرة', 'Beheira'),
    ('EG-KFS', 'كفر الشيخ', 'Kafr El Sheikh'),
    ('EG-DT', 'دمياط', 'Damietta'),
    ('EG-PTS', 'بورسعيد', 'Port Said'),
    ('EG-IS', 'الإسماعيلية', 'Ismailia'),
    ('EG-SUZ', 'السويس', 'Suez'),
    ('EG-FYM', 'الفيوم', 'Faiyum'),
    ('EG-BNS', 'بني سويف', 'Beni Suef'),
    ('EG-MN', 'المنيا', 'Minya'),
    ('EG-AST', 'أسيوط', 'Asyut'),
    ('EG-SHG', 'سوهاج', 'Sohag'),
    ('EG-KN', 'قنا', 'Qena'),
    ('EG-LX', 'الأقصر', 'Luxor'),
    ('EG-ASN', 'أسوان', 'Aswan'),
    ('EG-BA', 'البحر الأحمر', 'Red Sea'),
    ('EG-WAD', 'الوادي الجديد', 'New Valley'),
    ('EG-MT', 'مطروح', 'Matrouh'),
    ('EG-SIN', 'شمال سيناء', 'North Sinai'),
    ('EG-JS', 'جنوب سيناء', 'South Sinai'),
]

# iso2, name_ar, name_en, dial_code, mobile_pattern, is_active, sort_order, [(city_ar, city_en)]
COUNTRIES = [
    ('EG', 'مصر', 'Egypt', '+20', r'^01[0125]\d{8}$', True, 0,
     [(ar, en) for _code, ar, en in EGYPT_GOVERNORATES]),
    ('SA', 'السعودية', 'Saudi Arabia', '+966', r'^05\d{8}$', False, 10, [
        ('الرياض', 'Riyadh'), ('جدة', 'Jeddah'), ('مكة المكرمة', 'Makkah'),
        ('المدينة المنورة', 'Madinah'), ('الدمام', 'Dammam'),
    ]),
    ('AE', 'الإمارات', 'United Arab Emirates', '+971', r'^05[024568]\d{7}$', False, 20, [
        ('أبوظبي', 'Abu Dhabi'), ('دبي', 'Dubai'), ('الشارقة', 'Sharjah'), ('عجمان', 'Ajman'),
    ]),
    ('KW', 'الكويت', 'Kuwait', '+965', r'^[569]\d{7}$', False, 30, [
        ('مدينة الكويت', 'Kuwait City'), ('حولي', 'Hawalli'), ('الأحمدي', 'Ahmadi'), ('الجهراء', 'Jahra'),
    ]),
    ('QA', 'قطر', 'Qatar', '+974', r'^[3567]\d{7}$', False, 40, [
        ('الدوحة', 'Doha'), ('الريان', 'Al Rayyan'), ('الوكرة', 'Al Wakrah'),
    ]),
    ('BH', 'البحرين', 'Bahrain', '+973', r'^3\d{7}$', False, 50, [
        ('المنامة', 'Manama'), ('المحرق', 'Muharraq'), ('الرفاع', 'Riffa'),
    ]),
    ('OM', 'عُمان', 'Oman', '+968', r'^[79]\d{7}$', False, 60, [
        ('مسقط', 'Muscat'), ('صلالة', 'Salalah'), ('صحار', 'Sohar'), ('نزوى', 'Nizwa'),
    ]),
]


def seed_geo(apps, schema_editor):
    Country = apps.get_model('store', 'Country')
    City = apps.get_model('store', 'City')
    for iso2, name_ar, name_en, dial_code, pattern, is_active, sort_order, cities in COUNTRIES:
        country, _ = Country.objects.get_or_create(
            iso2=iso2,
            defaults={
                'name_ar': name_ar,
                'name_en': name_en,
                'dial_code': dial_code,
                'mobile_pattern': pattern,
                'is_active': is_active,
                'sort_order': sort_order,
            },
        )
        for position, (city_ar, city_en) in enumerate(cities):
            City.objects.get_or_create(
                country=country,
                name_ar=city_ar,
                defaults={'name_en': city_en, 'is_active': True, 'sort_order': position},
            )


def unseed_geo(apps, schema_editor):
    Country = apps.get_model('store', 'Country')
    Country.objects.filter(iso2__in=[row[0] for row in COUNTRIES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('store', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_geo, unseed_geo),
    ]
