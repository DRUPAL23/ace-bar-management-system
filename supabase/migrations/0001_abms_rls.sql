-- Apply after Alembic creates the tables. Supabase user IDs are stored in organization_members.user_id.
alter table public.organizations enable row level security;
alter table public.branches enable row level security;
alter table public.organization_members enable row level security;
alter table public.product_categories enable row level security;
alter table public.products enable row level security;
alter table public.inventory_balances enable row level security;
alter table public.inventory_movements enable row level security;
alter table public.sales enable row level security;
alter table public.sale_items enable row level security;
alter table public.payments enable row level security;
create or replace function public.abms_user_in_org(target_org uuid) returns boolean language sql stable security definer set search_path=public as $$ select exists(select 1 from public.organization_members m where m.organization_id=target_org and m.user_id=auth.uid()::text and m.is_active=true); $$;
create policy org_member_read on public.organizations for select to authenticated using (public.abms_user_in_org(id));
create policy branch_member_read on public.branches for select to authenticated using (public.abms_user_in_org(organization_id));
create policy membership_self_read on public.organization_members for select to authenticated using (user_id=auth.uid()::text or public.abms_user_in_org(organization_id));
create policy category_member_read on public.product_categories for select to authenticated using (public.abms_user_in_org(organization_id));
create policy product_member_read on public.products for select to authenticated using (public.abms_user_in_org(organization_id));
create policy balance_member_read on public.inventory_balances for select to authenticated using (public.abms_user_in_org(organization_id));
create policy movement_member_read on public.inventory_movements for select to authenticated using (public.abms_user_in_org(organization_id));
create policy sale_member_read on public.sales for select to authenticated using (public.abms_user_in_org(organization_id));
create policy sale_item_member_read on public.sale_items for select to authenticated using (exists(select 1 from public.sales s where s.id=sale_id and public.abms_user_in_org(s.organization_id)));
create policy payment_member_read on public.payments for select to authenticated using (exists(select 1 from public.sales s where s.id=sale_id and public.abms_user_in_org(s.organization_id)));
-- All writes go through the API with tenant and role checks. Do not grant direct client writes.