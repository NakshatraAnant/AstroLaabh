"""Row-level security, append-only audit log and grants for the application role."""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Tables that belong to one conversation and must follow its visibility.
BY_CONVERSATION = ["conversation_media", "utterances", "transcripts", "analyses", "product_claims", "risk_flags", "follow_up_actions",
                   "reviewer_feedback", "customer_reports"]
BY_ANALYSIS = ["evaluation_scores", "evidence_references", "customer_questions"]


def upgrade() -> None:
    op.execute("""
        create function app_scope() returns text language sql stable as $$ select coalesce(current_setting('app.scope', true), 'none') $$;
        create function app_user() returns uuid language sql stable as $$ select nullif(current_setting('app.user_id', true), '')::uuid $$;
        create function app_staff() returns uuid language sql stable as $$ select nullif(current_setting('app.staff_id', true), '')::uuid $$;
    """)
    op.execute("alter table conversations enable row level security")
    op.execute("""
        create policy conversations_scope on conversations for all
        using (app_scope() = 'all' or (app_scope() = 'own' and (created_by = app_user() or staff_id = app_staff())))
        with check (app_scope() = 'all' or (app_scope() = 'own' and (created_by = app_user() or staff_id = app_staff())))
    """)
    for table in BY_CONVERSATION:
        op.execute(f"alter table {table} enable row level security")
        op.execute(f"""create policy {table}_scope on {table} for all
            using (app_scope() = 'all' or exists (select 1 from conversations c where c.id = {table}.conversation_id))
            with check (app_scope() = 'all' or exists (select 1 from conversations c where c.id = {table}.conversation_id))""")
    for table in BY_ANALYSIS:
        op.execute(f"alter table {table} enable row level security")
        op.execute(f"""create policy {table}_scope on {table} for all
            using (app_scope() = 'all' or exists (select 1 from analyses a where a.id = {table}.analysis_id))
            with check (app_scope() = 'all' or exists (select 1 from analyses a where a.id = {table}.analysis_id))""")
    op.execute("alter table notifications enable row level security")
    op.execute("""create policy notifications_scope on notifications for all
        using (app_scope() = 'all' or user_id = app_user()) with check (true)""")

    op.execute("""
        create function audit_is_append_only() returns trigger language plpgsql as $$
        begin raise exception 'audit_logs is append-only'; end $$;
        create trigger audit_no_change before update or delete on audit_logs for each row execute function audit_is_append_only();
        create trigger audit_no_truncate before truncate on audit_logs for each statement execute function audit_is_append_only();
    """)

    # The API and worker connect as astro_app: it can change data but not the schema, policies or audit history.
    schema = op.get_bind().exec_driver_sql("select quote_ident(current_schema())").scalar()
    op.execute(f"""
        do $$ begin
            if not exists (select 1 from pg_roles where rolname = 'astro_app') then create role astro_app login nosuperuser nobypassrls; end if;
        end $$;
        grant usage on schema {schema} to astro_app;
        grant select, insert, update, delete on all tables in schema {schema} to astro_app;
        grant usage, select on all sequences in schema {schema} to astro_app;
        revoke update, delete, truncate on audit_logs from astro_app;
        revoke all on alembic_version from astro_app;
        grant select on alembic_version to astro_app;
    """)


def downgrade() -> None:
    op.execute("drop trigger audit_no_change on audit_logs; drop trigger audit_no_truncate on audit_logs; drop function audit_is_append_only()")
    for table in ["conversations", "notifications", *BY_CONVERSATION, *BY_ANALYSIS]:
        op.execute(f"drop policy {table}_scope on {table}")
        op.execute(f"alter table {table} disable row level security")
    op.execute("drop function app_scope(); drop function app_user(); drop function app_staff()")
