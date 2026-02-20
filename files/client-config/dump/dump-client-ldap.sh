#!/bin/bash

bareosdir=/var/bareos-dump/backup/
muana=muana.ufpa.br
vatapa=vatapa.ufpa.br
ldap2=ldap2.ufpa.br

#
# Muana - 200.239.64.3
#
ldapsearch -LLL -ZZ -x -h $muana -D cn=admin,o=UFPA -b o=UFPA -w secret | gzip > $bareosdir/muana-ldap.ldif.gz
ldapsearch -LLL -ZZ -x -h $muana -D cn=admin,o=UFPA -b o=UFPA -w secret \* + | gzip > $bareosdir/muana-ldap-full.ldif.gz

#
# Vatapa - 200.239.64.223
#
ldapsearch -LLL -x -h $vatapa -D cn=admin,o=UFPA -b o=UFPA -w secret | gzip > $bareosdir/vatapa-ldap.ldif.gz
ldapsearch -LLL -x -h $vatapa -D cn=admin,o=UFPA -b o=UFPA -w secret \* + | gzip > $bareosdir/vatapa-ldap-full.ldif.gz

#
# Ldap2 - 10.222.1.166
#
ldapsearch -LLL -x -h $ldap2 -D cn=admin,dc=ufpa,dc=br -b dc=ufpa,dc=br -w secret | gzip > $bareosdir/ldap2-ldap.ldif.gz
ldapsearch -LLL -x -h $ldap2 -D cn=admin,dc=ufpa,dc=br -b dc=ufpa,dc=br -w secret \* + | gzip > $bareosdir/ldap2-ldap-full.ldif.gz

