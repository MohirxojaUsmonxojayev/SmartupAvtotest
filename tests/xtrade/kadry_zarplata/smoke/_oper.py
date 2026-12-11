"""ACC/DED/PYT smoke'lari uchun umumiy qadamlar (bitta a2 forma, tur suffix'i bilan)."""
import allure

from utils.step import step

from ..pages.oper_type_page import OperTypePage
from ._common import i18n_status, missing

ACTIONS = ["Просмотр", "Изменить", "Неактивный", "Удалить"]


def row_actions(ot: OperTypePage) -> list[str]:
    with step(f"1 - {ot.TITLE} → birinchi qator", expected=", ".join(ACTIONS)):
        ot.open()
        return ot.row_actions(ot.first_row())


# Ko'rish sahifasi bo'sh maydonni umuman ko'rsatmaydi (jonli, 11.11.2026: 25 ta yozuv ko'rildi) — TC ro'yxatidagi
# quyidagilar faqat qiymat bo'lsa chiqadi. Ular tekshiriladi-yu, yo'qligi faqat Allure'ga yoziladi (TC ma'lumotga bog'liq).
CONDITIONAL = {"Код", "Порядковый номер", "Альтернативное название", "Примечание", "Ставка НДФЛ (%)", "ИНПС (%)",
               "ЕСП (%)", "Счет дебет", "Счет кредит", "Физическое лицо", "Сотрудник"}
TYPOS = {"Вид операции": "Вид орперации", "Счет дебет": "Счет дебит"}   # KDR-003: to'g'ri → UI'dagi


def view_labels(ot: OperTypePage, expected: list[str]) -> dict:
    """Birinchi qator → «Просмотр». Qaytaradi: always_missing (doim chiqadigan, yo'q), conditional_missing,
    typos (KDR-003: UI'da noto'g'ri yozilgan yorliqlar), tabs."""
    with step(f"1 - {ot.TITLE} → birinchi qator → «Просмотр»"):
        ot.open()
        ot.row_actions(ot.first_row())
        ot.b.click_button("Просмотр")
        ot.b.expect_form_open("просмотр")
        ot.settle()      # CODE-043: 1,5 s o'rniga
    with step("2 - Maydonlar", expected=", ".join(expected)):
        labels = ot.form_labels()
        typos = [bad for good, bad in TYPOS.items() if good in expected and bad in labels]
        shown = labels + [good for good, bad in TYPOS.items() if bad in labels]   # imlo alohida tekshiriladi
        miss = missing(expected, shown)
        out = {"always_missing": [m for m in miss if m not in CONDITIONAL],
               "conditional_missing": [m for m in miss if m in CONDITIONAL], "typos": typos, "labels": labels}
        allure.attach(str(out), name="korish_yorliqlari", attachment_type=allure.attachment_type.TEXT)
    with step("3 - Har tab xatosiz yuklanadi"):
        out["tabs"] = ot.tabs_without_error()
    return out


def create_form(ot: OperTypePage, expected: list[str], i18n: list, i18n_file: str) -> tuple[list[str], list[int]]:
    with step(f"1 - {ot.TITLE} → «Создать»"):
        ot.open_create()
    with step("2 - Maydonlar", expected=", ".join(expected)):
        miss = missing(expected, ot.form_labels())
    with step(f"3 - GET …/i18n/…/{i18n_file}", expected="200"):
        st = i18n_status(i18n, "/" + i18n_file)
    return miss, st


def empty_save(ot: OperTypePage, name: str | None = None) -> tuple[list[str], int, bool]:
    """«Создать» → (Название) → «Сохранить». Qaytaradi (qizil maydonlar, ko'rinadigan dialog soni, forma ochiq qoldimi)."""
    ot.open_create()
    if name:
        ot.fill(name=name)
    url = ot.page.url
    with step("«Сохранить»", expected="tasdiq yo'q; majburiy maydonlar qizil; yozuv yaratilmaydi"):
        ot.b.click_button("Сохранить")
        ot.page.wait_for_timeout(1_500)
        dialogs = ot.page.locator("[role=dialog]:visible").count()
        red = ot.red_fields()
    return red, dialogs, ot.page.url == url


def crud(ot: OperTypePage, name: str, code: str, debit: str | None, view_title: str, edit_title: str) -> dict:
    """TC «CRUD»: yaratish → ko'rish → tahrir (Название = name+'e') → o'chirish. Natijalar dict'da, assert chaqiruvchida
    (o'chirish doim bajariladi — yozuv qolmasin)."""
    out = {}
    with step(f"1 - «Создать»: Название {name}, Код {code}{f', Счёт дебет {debit}' if debit else ''} → Сохранить"):
        out["create_err"] = ot.create(name, code, debit)
        if out["create_err"] is not None:
            raise AssertionError(f"Yaratilmadi: {out['create_err']}")
        out["row"] = ot.find_row(name).first.inner_text().replace("\n", " | ")
    with step(f"2 - «Просмотр»: Название {name}, Код {code}"):
        ot.open_view(name)
        out["view_title"] = ot.page.title()
        out["view"] = (ot.value("Название"), ot.value("Код"))
    edited = name + "e"
    with step(f"3 - «Изменить» → Название {edited} → Сохранить"):
        ot.open_edit_from_list(name)
        out["edit_title"] = ot.page.title()
        ot.fill(name=edited)
        out["edit_err"] = ot.submit("Сохранить")
        out["edited_in_list"] = ot.find_row(edited).count() > 0
    target = edited if out["edited_in_list"] else name
    with step(f"4 - «Удалить» {target} → «Да»", expected="qator yo'qoladi"):
        out["delete_text"] = ot.delete(target)
    out["edited"] = edited
    return out
