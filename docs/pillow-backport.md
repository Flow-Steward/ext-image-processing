# Pillow security backport

Pillow retains its upstream internal ABI version, 13.0.0. The installed Python distribution reports 13.0.0.post1+flowsteward.1. The remaining files come from the SHA-256-verified official wheel, except for wheel metadata and RECORD.

The sdist, official wheels and builder image digests are recorded in pillow-backport.json. Verify and extract the sdist next to the wheel files, then apply patches/pillow-CVE-2026-137940.patch from the extracted source directory. Run the rebuild_pillow_wheel.py script with the directory containing the sdist checkout and wheels as its argument, using /opt/python/cp312-cp312/bin/python in each recorded image. Compare the output wheel and native module SHA-256 digests with those in the provenance file.
