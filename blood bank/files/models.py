from datetime import date

BLOOD_TYPES = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")

# recipient type -> donor types that can give to it (ABO / Rh red cells)
CAN_RECEIVE = {
    "O-": ("O-",),
    "O+": ("O-", "O+"),
    "A-": ("O-", "A-"),
    "A+": ("O-", "O+", "A-", "A+"),
    "B-": ("O-", "B-"),
    "B+": ("O-", "O+", "B-", "B+"),
    "AB-": ("O-", "A-", "B-", "AB-"),
    "AB+": BLOOD_TYPES,
}

DONATION_GAP_DAYS = 90
SHELF_LIFE_DAYS = 35
LOW_STOCK = 5
EXPIRY_WARNING_DAYS = 3


class ValidationError(Exception):
    pass


class Donor:
    def __init__(self, name, blood_type, phone, last_donation=None, did=None):
        self.id = did
        self.name = name.strip()
        self.blood_type = blood_type
        self.phone = phone.strip()
        self.last_donation = last_donation
        self.validate()

    def validate(self):
        if not self.name:
            raise ValidationError("Name is required")
        if self.blood_type not in BLOOD_TYPES:
            raise ValidationError("Choose a blood type")
        if not self.phone.isdigit() or not 7 <= len(self.phone) <= 15:
            raise ValidationError("Phone must be 7-15 digits")

    def days_to_wait(self, today):
        if not self.last_donation:
            return 0
        passed = (today - date.fromisoformat(self.last_donation)).days
        return max(0, DONATION_GAP_DAYS - passed)

    def is_eligible(self, today):
        return self.days_to_wait(today) == 0

    def __str__(self):
        return f"{self.name} ({self.blood_type})"


class BloodUnit:
    def __init__(self, uid, donor_id, blood_type, collected, expires, status):
        self.id = uid
        self.donor_id = donor_id
        self.blood_type = blood_type
        self.collected = collected
        self.expires = expires
        self.status = status

    def days_left(self, today):
        return (date.fromisoformat(self.expires) - today).days


class BloodRequest:
    def __init__(self, hospital, blood_type, units,
                 rid=None, issued=0, status="pending"):
        self.id = rid
        self.hospital = hospital.strip()
        self.blood_type = blood_type
        self.units = units
        self.issued = issued
        self.status = status
        self.validate()

    def validate(self):
        if not self.hospital:
            raise ValidationError("Hospital is required")
        if self.blood_type not in BLOOD_TYPES:
            raise ValidationError("Choose a blood type")
        if not 1 <= self.units <= 20:
            raise ValidationError("Units must be 1-20")
