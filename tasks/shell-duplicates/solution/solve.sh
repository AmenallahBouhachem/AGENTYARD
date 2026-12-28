export LC_ALL=C
declare -A first
count=0 bytes=0
while IFS= read -r file; do
  sum=$(sha256sum < "$file")
  if [ -n "${first[$sum]}" ]; then
    count=$((count + 1)) bytes=$((bytes + $(stat -c %s "$file")))
    ln -sfr "${first[$sum]}" "$file"
  else
    first[$sum]=$file
  fi
done < <(find files -type f -size +0 | sort)
echo "$count $bytes" > saved.txt
