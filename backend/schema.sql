-- Apply once to the dedicated app database. No access to neon_auth tables is required.
begin;
create schema paper;
revoke all on schema paper from public;
create table paper.accounts (
  id text primary key, email text not null, created_at timestamptz not null default now()
);
create table paper.sessions (
  digest text primary key, owner text not null references paper.accounts,
  expires timestamptz not null default now()+interval '7 days'
);
create index on paper.sessions(expires);
create table paper.throttle (
  bucket text primary key, hits integer not null, expires timestamptz not null
);
create index on paper.throttle(expires);
create table paper.jobs (
  id uuid primary key, owner text not null references paper.accounts,
  kind text not null check(kind in ('trial','paid')), style text not null check(style in ('ink','paper','night')),
  state text not null default 'pending' check(state in ('pending','held','done','returned')),
  cost integer not null check(cost>0), billable boolean not null default true,
  created_at timestamptz not null default now()
);
create unique index single_trial on paper.jobs(owner) where kind='trial' and state!='returned';
create index on paper.jobs(created_at) where billable;
create index on paper.jobs(owner,created_at desc);
create table paper.orders (
  id uuid primary key, owner text not null references paper.accounts,
  amount integer not null check(amount>0), currency text not null, credits integer not null check(credits>0),
  state text not null default 'created' check(state in ('created','paid','review','refunded','expired')),
  payment_ref text unique, receipt text, created_at timestamptz not null default now(), paid_at timestamptz
);
create index on paper.orders(owner,created_at desc);
create table paper.events (
  id text primary key, order_id uuid not null references paper.orders,
  state text not null, created_at timestamptz not null default now()
);
create table paper.ledger (
  owner text not null references paper.accounts, source uuid not null,
  reason text not null check(reason in ('purchase','refund','generation','return','trial','trial_return')),
  delta integer not null, created_at timestamptz not null default now(), primary key(source,reason)
);
create index on paper.ledger(owner,created_at desc);
commit;
