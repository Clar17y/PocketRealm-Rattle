DO $pocketrealm_guard$
BEGIN
  IF current_database() <> 'pocketrealm_parity' THEN
    RAISE EXCEPTION 'bootstrap refused: expected database pocketrealm_parity, got %', current_database();
  END IF;
  IF EXISTS (
    SELECT 1
    FROM pg_catalog.pg_class c
    JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public'
      AND c.relkind IN ('r', 'p', 'v', 'm', 'f', 'S')
  ) THEN
    RAISE EXCEPTION 'bootstrap refused: public schema is not empty';
  END IF;
  IF EXISTS (
    SELECT 1
    FROM pg_catalog.pg_type t
    JOIN pg_catalog.pg_namespace n ON n.oid = t.typnamespace
    WHERE n.nspname = 'public'
      AND t.typtype = 'e'
  ) THEN
    RAISE EXCEPTION 'bootstrap refused: public schema already has enum types';
  END IF;
END
$pocketrealm_guard$;
SET search_path = public;
