import tkinter as tk

from database import Database
from service import BloodBankService
from gui import App


def main():
    db = Database("bloodbank.db")
    service = BloodBankService(db)
    root = tk.Tk()
    App(root, service)
    root.mainloop()


if __name__ == "__main__":
    main()
