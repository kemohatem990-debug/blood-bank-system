from datetime import date, timedelta

from database import Database
from service import BloodBankService
from models import ValidationError

svc = BloodBankService(Database(":memory:"))
clock = {"now": date(2026, 12, 1)}
svc.today = lambda: clock["now"]


def expect_error(label, func, *args):
    try:
        func(*args)
        print("FAIL (no error):", label)
    except ValidationError as e:
        print("OK  ", label, "->", e)


# donors
a = svc.register_donor("Karim", "O-", "01012345678")
b = svc.register_donor("Sara", "A+", "01098765432")
expect_error("duplicate phone", svc.register_donor, "X", "A+", "01012345678")
expect_error("bad name", svc.register_donor, " ", "A+", "01011111111")
expect_error("bad phone", svc.register_donor, "Y", "A+", "abc")

# donations: 90-day rule, 35-day shelf life
print("expires:", svc.record_donation(a))
expect_error("donate again too soon", svc.record_donation, a)
svc.record_donation(b)
print("stock:", svc.stock_counts())
print("low stock:", svc.low_stock_types())

# requests: compatibility and issuing
rid = svc.create_request("City Hosp.", "A-", 2)
print("compatible for A-:", [(u.id, u.blood_type) for u in svc.compatible_units("A-")])
print("issued:", svc.issue_units(rid), "status:", svc.list_requests()[0].status)
expect_error("no stock left", svc.issue_units, rid)
rid2 = svc.create_request("Nile Hosp.", "AB+", 3)
print("issued:", svc.issue_units(rid2), "status:", svc.list_requests()[0].status)
expect_error("bad units", svc.create_request, "H", "A+", 0)

# expiry (unit of donor c is never issued)
c = svc.register_donor("Omar", "B+", "01055555555")
svc.record_donation(c)
clock["now"] = date(2026, 12, 1) + timedelta(days=100)
print("expired removed:", svc.remove_expired())
print("donor can donate again:", svc.record_donation(a) is not None)
