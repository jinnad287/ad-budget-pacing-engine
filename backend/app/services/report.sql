WITH series AS (
 SELECT c.id,c.name,c.channel,c.budget,day,cost,clicks,impressions,conversions,
 cost/NULLIF(conversions,0)/1000000 AS cpa,
 cost/NULLIF(clicks::numeric,0)/1000000 AS cpc,
 clicks*100.0/NULLIF(impressions,0) AS ctr
 FROM campaigns c JOIN metrics ON campaign=c.id
 WHERE account=%s AND day BETWEEN %s AND %s
), scores AS (
 SELECT s.*,k.metric,k.value,avg(k.value) OVER w AS baseline,
 stddev_samp(k.value) OVER w AS deviation,count(k.value) OVER w AS samples
 FROM series s CROSS JOIN LATERAL
 (VALUES ('CPA',cpa),('CPC',cpc),('CTR',ctr)) k(metric,value)
 WINDOW w AS (PARTITION BY id,k.metric ORDER BY day
 RANGE BETWEEN INTERVAL '7 days' PRECEDING AND INTERVAL '1 day' PRECEDING)
)
SELECT *, (value-baseline)/NULLIF(deviation,0) AS z
FROM scores WHERE day=%s ORDER BY id,metric
