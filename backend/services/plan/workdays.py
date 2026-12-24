# =========================
# HARI KERJA PER PROJECT. Rumus yang sama ada di frontend/src/features/plan/workdays.js untuk hitungan langsung di form.
# =========================
from datetime import date, timedelta

aWEEK = [0, 1, 2, 3, 4]  # Senin sampai Jumat (Senin = 0)
_vDAY = timedelta(days=1)


class Calendar:
    def __init__(self, pPlan: dict):
        self.aDays = set(pPlan["AWORKDAYS"])
        self.aOff = set()
        for v in pPlan["AHOLIDAYS"]:
            d, dTo = date.fromisoformat(v["DFROM"]), date.fromisoformat(v["DTO"])
            while d <= dTo:
                self.aOff.add(d)
                d += _vDAY

    def is_work(self, pDay: date) -> bool:
        return pDay.weekday() in self.aDays and pDay not in self.aOff

    def count(self, pFrom: date, pTo: date) -> int:
        """Jumlah hari kerja dari pFrom sampai pTo, keduanya ikut dihitung."""
        return sum(self.is_work(pFrom + timedelta(days=n)) for n in range((pTo - pFrom).days + 1))

    def snap(self, pDay: date) -> date:
        """Hari kerja pertama, mulai dari hari itu sendiri."""
        while not self.is_work(pDay):
            pDay += _vDAY
        return pDay

    def finish(self, pStart: date, pDays: int) -> date:
        """Hari terakhir dari pekerjaan yang lamanya pDays hari kerja."""
        d = self.snap(pStart)
        for _ in range(max(1, pDays) - 1):
            d = self.snap(d + _vDAY)
        return d

    def move(self, pDay: date, pDays: int) -> date:
        """Mundur (positif) atau maju (negatif) sebanyak pDays hari kerja."""
        d, vStep = pDay, _vDAY if pDays > 0 else -_vDAY
        while pDays:
            d += vStep
            if self.is_work(d):
                pDays += -1 if pDays > 0 else 1
        return d

    def move_range(self, pFrom: date, pTo: date, pDays: int) -> tuple[date, date]:
        """Digeser dengan lama hari kerja yang tetap sama."""
        dFrom = self.snap(self.move(pFrom, pDays))
        return dFrom, self.finish(dFrom, self.count(pFrom, pTo))
