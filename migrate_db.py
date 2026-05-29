import sqlite3
import os
import re

# قائمة بيضاء لأسماء الأعمدة والأنواع المسموح بها
_ALLOWED_COL_NAME_RE = re.compile(r'^[a-z_][a-z0-9_]{0,63}$')
_ALLOWED_COL_TYPES = {"TEXT", "INTEGER", "REAL", "BLOB", "NUMERIC"}

def _safe_alter_table(cursor, table: str, col_name: str, col_type: str):
    """
    تنفيذ ALTER TABLE بأمان عبر قائمة بيضاء للاسم والنوع.
    يرفض أي قيمة لا تطابق النمط المسموح به.
    """
    if not _ALLOWED_COL_NAME_RE.match(col_name):
        raise ValueError(f"اسم عمود غير مسموح: {col_name!r}")
    if col_type.upper() not in _ALLOWED_COL_TYPES:
        raise ValueError(f"نوع عمود غير مسموح: {col_type!r}")
    # الآن المعاملات تم التحقق منها — الاستعلام آمن
    cursor.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type.upper()}")


def migrate_database(db_path: str):
    print(f"Checking database at: {db_path}")
    if not os.path.exists(db_path):
        print("Database file does not exist yet. It will be created with correct columns upon startup.")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get existing columns in 'people' table
    cursor.execute("PRAGMA table_info(people)")
    columns = [row[1] for row in cursor.fetchall()]

    new_columns = {
        "tribe": "TEXT",
        "clan": "TEXT",
        "big_family": "TEXT",
        "small_family": "TEXT",
        "marital_status": "TEXT",
        "father_name": "TEXT",
        "mother_name": "TEXT",
        "spouses_names": "TEXT"
    }

    mutated = False
    for col_name, col_type in new_columns.items():
        if col_name not in columns:
            print(f"Adding column '{col_name}' to 'people' table...")
            _safe_alter_table(cursor, "people", col_name, col_type)
            mutated = True
        else:
            print(f"Column '{col_name}' already exists.")

    indexes_to_create = [
        "CREATE INDEX IF NOT EXISTS ix_people_first_name ON people (first_name)",
        "CREATE INDEX IF NOT EXISTS ix_people_last_name ON people (last_name)",
        "CREATE INDEX IF NOT EXISTS ix_people_tribe ON people (tribe)",
        "CREATE INDEX IF NOT EXISTS ix_people_big_family ON people (big_family)",
        "CREATE UNIQUE INDEX IF NOT EXISTS uix_tree_user_access ON tree_access (tree_id, user_id)",
        "CREATE INDEX IF NOT EXISTS ix_relationships_person1_id ON relationships (person1_id)",
        "CREATE INDEX IF NOT EXISTS ix_relationships_person2_id ON relationships (person2_id)",
        "CREATE INDEX IF NOT EXISTS ix_relationships_relationship_type ON relationships (relationship_type)"
    ]

    for index_query in indexes_to_create:
        cursor.execute(index_query)
        mutated = True

    if mutated:
        conn.commit()
        print("Migration completed successfully!")
    else:
        print("No migration needed.")

    conn.close()

if __name__ == "__main__":
    db_file = "family_tree.db"
    migrate_database(db_file)

