find logs -name '*.log' -empty -delete
for log in $(find logs -name '*.log' | sort); do
  if [[ $(basename "$log") < 2026-12-01 ]]; then
    echo "$(grep -c ERROR "$log") $log.gz" >> report.txt
    gzip "$log"
  fi
done
