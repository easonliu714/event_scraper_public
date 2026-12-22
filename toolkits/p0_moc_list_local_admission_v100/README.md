# MOC LIST local admission V100
Offline evidence only. No source GET, grant, remote Claim, DETAIL, CAS or publication. Existing TWTC/CKSMH evidence must not be reused or removed.

Required: Termux bash, git, Python, BeautifulSoup; a separate checkout at accepted commit e994acbe60acfa7aa544e1d3f7f0b0f5023e98af, an existing empty private 0700 directory named moc-list-*, and independently obtained local terms evidence outside both checkout and root. Supply an independently confirmed SHA256, not a placeholder or automatically computed approval. The evidence does not approve terms or robots404. Do not acquire new official source evidence under this toolkit.

After verifying the externally supplied ZIP SHA256 and extracting to a new directory, run:

```
bash run_admission.sh "$CHECKOUT" "$ROOT" "$TERMS_FILE" "$TERMS_SHA256" "$RUN_ID"
```

All paths must be absolute, checkout/root canonical. Preserve stdout as admission evidence outside the state directory; never overwrite existing evidence. Successful output has LOCAL_ADMISSION_EVIDENCE_ONLY, NOT_GRANTED, OWNER_REVIEW_REQUIRED, source_gets=0. Return the JSON for independent review. No Android execution is implied by Linux packaging tests.
