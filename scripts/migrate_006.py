"""Backfill dan verifikasi relasi produk untuk snapshot regresi migration 006."""

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.db import get_db_connection


def _product_id(value: Any, snapshot_id: int, field: str) -> int:
    if isinstance(value, bool) or value is None:
        raise RuntimeError(f"Snapshot {snapshot_id}: {field} kosong atau tidak dapat dipetakan.")
    try:
        result = int(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise RuntimeError(f"Snapshot {snapshot_id}: {field}={value!r} tidak dapat dipetakan.") from exc
    if result <= 0 or str(value).strip() != str(result):
        raise RuntimeError(f"Snapshot {snapshot_id}: {field}={value!r} tidak valid.")
    return result


def extract_product_ids(payload: Any, products: dict[int, str], snapshot_id: int) -> set[int]:
    if not isinstance(payload, dict):
        raise RuntimeError(f"Snapshot {snapshot_id}: konfigurasi_json bukan object JSON.")
    name_to_id = {name.strip(): product_id for product_id, name in products.items()}
    ids: set[int] = set()

    observations = payload.get("observasi") or []
    testing = payload.get("titik_uji") or []
    if not isinstance(observations, list) or not isinstance(testing, list):
        raise RuntimeError(f"Snapshot {snapshot_id}: observasi/titik_uji bukan array.")

    for key in ("observasi", "titik_uji"):
        for index, row in enumerate(payload.get(key) or []):
            if not isinstance(row, dict):
                raise RuntimeError(f"Snapshot {snapshot_id}: {key}[{index}] bukan object.")
            if row.get("produk_id") is not None:
                product_id = _product_id(row["produk_id"], snapshot_id, f"{key}.produk_id")
                if product_id not in products:
                    raise RuntimeError(f"Snapshot {snapshot_id}: produk_id={product_id} tidak ditemukan.")
                if key == "titik_uji":
                    ids.add(product_id)

    for index, row in enumerate(testing):
        if not isinstance(row, dict):
            raise RuntimeError(f"Snapshot {snapshot_id}: titik_uji[{index}] bukan object.")
        if row.get("produk_id") is not None:
            product_id = _product_id(row["produk_id"], snapshot_id, "titik_uji.produk_id")
            if product_id in products:
                ids.add(product_id)

    for index, row in enumerate(observations):
        name = row.get("nama_produk")
        if name is not None:
            normalized = str(name).strip()
            if normalized not in name_to_id:
                raise RuntimeError(f"Snapshot {snapshot_id}: produk '{name}' pada observasi tidak dapat dipetakan.")

    if not ids:
        for index, row in enumerate(observations):
            name = row.get("nama_produk")
            if name is None:
                continue
            normalized = str(name).strip()
            if normalized not in name_to_id:
                raise RuntimeError(f"Snapshot {snapshot_id}: produk '{name}' tidak ditemukan.")
            ids.add(name_to_id[normalized])

    if not ids:
        raise RuntimeError(f"Snapshot {snapshot_id}: tidak ada referensi produk yang dapat dipetakan.")
    unknown = ids - set(products)
    if unknown:
        raise RuntimeError(f"Snapshot {snapshot_id}: produk_id {sorted(unknown)} tidak ditemukan.")
    return ids


def migrate() -> tuple[int, int]:
    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id, nama_produk FROM produk")
            products = {int(row["id"]): str(row["nama_produk"]).strip() for row in cursor.fetchall()}
            cursor.execute("SELECT id, konfigurasi_json FROM hasil_regresi ORDER BY id")
            snapshots = list(cursor.fetchall())

            relations: list[tuple[int, int]] = []
            for snapshot in snapshots:
                snapshot_id = int(snapshot["id"])
                raw = snapshot["konfigurasi_json"]
                if not isinstance(raw, str) or not raw.strip():
                    raise RuntimeError(f"Snapshot {snapshot_id}: konfigurasi_json kosong.")
                try:
                    payload = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise RuntimeError(f"Snapshot {snapshot_id}: konfigurasi_json tidak valid.") from exc
                product_ids = extract_product_ids(payload, products, snapshot_id)
                relations.extend((snapshot_id, product_id) for product_id in sorted(product_ids))

            for snapshot_id, product_id in relations:
                cursor.execute(
                    "INSERT INTO hasil_regresi_produk (hasil_regresi_id, produk_id) VALUES (%s, %s) "
                    "ON DUPLICATE KEY UPDATE id = id",
                    (snapshot_id, product_id),
                )

            cursor.execute(
                "SELECT h.id AS snapshot_id FROM hasil_regresi h "
                "WHERE NOT EXISTS (SELECT 1 FROM hasil_regresi_produk hp WHERE hp.hasil_regresi_id = h.id)"
            )
            missing = [int(row["snapshot_id"]) for row in cursor.fetchall()]
            if missing:
                raise RuntimeError(f"Snapshot tanpa relasi produk: {missing}.")
            connection.commit()
            return len(snapshots), len(relations)
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
    finally:
        connection.close()


if __name__ == "__main__":
    snapshot_count, relation_count = migrate()
    print(f"Snapshot diperiksa: {snapshot_count}; relasi unik pada JSON: {relation_count}.")
    print("Seluruh snapshot memiliki relasi produk; migration dapat dijalankan ulang.")
