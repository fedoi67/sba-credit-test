SELECT query, calls, total_exec_time, mean_exec_time, shared_blks_hit, shared_blks_read
FROM pg_stat_statements WHERE dbid = (SELECT oid FROM pg_database WHERE datname=current_database()) ORDER BY calls DESC LIMIT 10;
SELECT query, calls, total_exec_time, blk_read_time, temp_blks_written
FROM pg_stat_statements WHERE dbid = (SELECT oid FROM pg_database WHERE datname=current_database()) ORDER BY total_exec_time DESC LIMIT 10;
SELECT relname, seq_scan, idx_scan, n_live_tup FROM pg_stat_user_tables WHERE schemaname='credit';
SELECT relname, indexrelname, idx_scan, idx_tup_read FROM pg_stat_user_indexes WHERE schemaname='credit';
SELECT relname, heap_blks_read, heap_blks_hit, pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_statio_user_tables WHERE schemaname='credit' ORDER BY pg_total_relation_size(relid) DESC;
