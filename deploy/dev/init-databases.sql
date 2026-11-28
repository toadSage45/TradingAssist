-- Dev only: one Postgres instance hosting both logical databases.
-- Production runs OLTP on the execution node and research on the home PC (plan §5.2).
CREATE DATABASE tradeassist_exec;
CREATE DATABASE tradeassist_research;
CREATE DATABASE tradeassist_test;
