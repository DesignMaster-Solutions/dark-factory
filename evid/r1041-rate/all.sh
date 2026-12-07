#!/bin/zsh
R=${0:A:h}; for i in 1 2 3; do zsh $R/$i/run.sh > $R/$i/run.out 2>&1; done; echo ": fim rc=0" > $R/done.txt
