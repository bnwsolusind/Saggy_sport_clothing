"""Validasi dan pemetaan error yang digunakan bersama layanan CRUD."""


class DuplicateRecordError(ValueError):
    """Kode/nama atau observasi periode sudah terdaftar."""


class RelatedRecordError(ValueError):
    """Operasi ditolak karena record lain merujuk ke data tersebut."""


def translate_database_error(error: Exception) -> Exception:
    error_number = getattr(error, "errno", None)
    if error_number == 1062:
        return DuplicateRecordError("Kode/nama produk atau observasi produk-periode sudah terdaftar.")
    if error_number in {1451, 1452}:
        return RelatedRecordError("Operasi tidak dapat dilakukan karena relasi data belum terpenuhi.")
    return error


def positive_id(value: object, label: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{label} harus berupa bilangan bulat positif.")
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} harus berupa bilangan bulat positif.") from exc
    if result <= 0 or str(value).strip() != str(result):
        raise ValueError(f"{label} harus berupa bilangan bulat positif.")
    return result


def nonnegative_int(value: object, label: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{label} harus berupa bilangan bulat nol atau lebih.")
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} harus berupa bilangan bulat nol atau lebih.") from exc
    if result < 0 or str(value).strip() != str(result):
        raise ValueError(f"{label} harus berupa bilangan bulat nol atau lebih.")
    return result
