import sqlite3
from datetime import date, timedelta

from models import (Donor, BloodUnit, BloodRequest, ValidationError,
                    BLOOD_TYPES, CAN_RECEIVE, SHELF_LIFE_DAYS,
                    LOW_STOCK, EXPIRY_WARNING_DAYS)


class BloodBankService:
    def __init__(self, db):
        self.db = db

    def today(self):
        return date.today()

    # ---------- donors ----------
    def register_donor(self, name, blood_type, phone):
        d = Donor(name, blood_type, phone)
        try:
            return self.db.add_donor(d.name, d.blood_type, d.phone)
        except sqlite3.IntegrityError:
            raise ValidationError("Phone already registered")

    def list_donors(self):
        return [Donor(r[1], r[2], r[4], r[3], r[0])
                for r in self.db.all_donors()]

    def record_donation(self, donor_id):
        rows = self.db.get_donor(donor_id)
        if not rows:
            raise ValidationError("Donor not found")
        r = rows[0]
        donor = Donor(r[1], r[2], r[4], r[3], r[0])
        today = self.today()
        wait = donor.days_to_wait(today)
        if wait:
            raise ValidationError(f"Donor must wait {wait} more days")
        expires = (today + timedelta(days=SHELF_LIFE_DAYS)).isoformat()
        self.db.add_unit(donor.id, donor.blood_type, today.isoformat(), expires)
        self.db.set_last_donation(donor.id, today.isoformat())
        return expires

    # ---------- stock ----------
    def stock_counts(self):
        counts = {t: 0 for t in BLOOD_TYPES}
        for blood_type, n in self.db.count_available(self.today().isoformat()):
            counts[blood_type] = n
        return counts

    def low_stock_types(self):
        counts = self.stock_counts()
        return [t for t in BLOOD_TYPES if counts[t] < LOW_STOCK]

    def expiring_count(self):
        today = self.today()
        last = today + timedelta(days=EXPIRY_WARNING_DAYS)
        return self.db.count_expiring(today.isoformat(), last.isoformat())

    def remove_expired(self):
        return self.db.mark_expired(self.today().isoformat())

    def list_units(self, status="available"):
        return [BloodUnit(*r) for r in self.db.units_by_status(status)]

    # ---------- requests ----------
    def create_request(self, hospital, blood_type, units):
        req = BloodRequest(hospital, blood_type, units)
        return self.db.add_request(req.hospital, req.blood_type, req.units)

    def list_requests(self):
        return [BloodRequest(r[1], r[2], r[3], r[0], r[4], r[5])
                for r in self.db.all_requests()]

    def compatible_units(self, blood_type):
        if blood_type not in CAN_RECEIVE:
            raise ValidationError("Choose a blood type")
        rows = self.db.available_of_types(CAN_RECEIVE[blood_type],
                                          self.today().isoformat())
        return [BloodUnit(*r) for r in rows]

    def issue_units(self, request_id):
        rows = self.db.get_request(request_id)
        if not rows:
            raise ValidationError("Request not found")
        r = rows[0]
        req = BloodRequest(r[1], r[2], r[3], r[0], r[4], r[5])
        if req.status == "fulfilled":
            raise ValidationError("Request already fulfilled")
        chosen = self.compatible_units(req.blood_type)[:req.units - req.issued]
        if not chosen:
            raise ValidationError("No compatible units available")
        for u in chosen:
            self.db.set_unit_status(u.id, "issued")
        issued = req.issued + len(chosen)
        status = "fulfilled" if issued >= req.units else "partial"
        self.db.update_request(req.id, issued, status)
        return len(chosen)
