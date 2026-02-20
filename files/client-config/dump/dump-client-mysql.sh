#!/bin/bash
data=`date -I`
BACKUPLOCATION=/var/bareos-dump/backup
ERRORLOCATION=/var/bareos-dump/error
SERVER=`cat /etc/hostname`

# back up all the mysql databases, into individual files so we can later restore them separately if needed.

echo " " > $ERRORLOCATION/erro-todos.txt
mysql -u bareos -p'secret' -B -N -e "show databases" | while read db
do
         BACKUPFILE=$BACKUPLOCATION/$db.sql
         echo "Backing up $db into $BACKUPFILE"
         /usr/bin/mysqldump -u bareos -p'secret' --verbose $db  2> $ERRORLOCATION/$db.txt >  $BACKUPFILE
         
done

