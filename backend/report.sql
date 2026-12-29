-- UTC day report. The reservation column is a conservative estimate, not the provider bill.
with days as (
  select date_trunc('day', now(), 'UTC') as today
), usage as (
  select count(*) as jobs,
    count(*) filter(where state='done') as delivered,
    count(*) filter(where state in ('pending','held')) as unconfirmed,
    coalesce(sum(cost) filter(where billable),0) as reserved_usd_cents
  from paper.jobs, days where created_at>=today
)
select * from usage;

select state, currency, count(*) as orders, sum(amount) as order_total_minor
from paper.orders where created_at>=date_trunc('day', now(), 'UTC')
group by state,currency;

select reason, count(*) as entries, sum(delta) as change_in_credits
from paper.ledger where created_at>=date_trunc('day', now(), 'UTC')
group by reason;

select id,state,created_at from paper.jobs
where state='held' or (state='pending' and created_at<now()-interval '10 minutes');

select id,payment_ref,state,created_at from paper.orders
where state='review' or (state='created' and created_at<now()-interval '1 day');

select count(*) as accounts_with_negative_balance
from (select owner from paper.ledger group by owner having sum(delta)<0) as overdrawn;

select o.id,o.state,coalesce(sum(l.delta),0) as recorded,o.credits as expected
from paper.orders o left join paper.ledger l on o.id=l.source and o.owner=l.owner
where o.state in ('paid','refunded')
group by o.id having coalesce(sum(l.delta),0)<>case when o.state='paid' then o.credits else 0 end;
