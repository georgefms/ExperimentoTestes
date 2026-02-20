#!/bin/sh
BACKUPLOCATION=/var/bareos-dump/backup/
SERVER=`cat /etc/hostname`
export PGPASSWORD="secret"

#executa o dumping do servidor

pg_dumpall -U bareos -h localhost  > $BACKUPLOCATION/dump-$SERVER.sql 
