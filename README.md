# Kindle dashboard

Turns a jailbroken Kindle Paperwhite 3 (7th gen) into a screen with the weather in Westminster, London, the state of the Tube, and the next days off.

How it works:
1. A GitHub Action runs `render.py` about every half hour. GitHub starts many of its timed runs late or not at all, so every hour has a timer of its own, and each run draws twice.
2. It gets the weather from Open-Meteo, the state of the lines from TfL and the bank holidays from GOV.UK, and saves `dashboard.png` (1072×1448, grayscale).
3. kindle-dash on the Kindle downloads that picture and shows it.

## Test locally
    pip install pillow
    python render.py --sample   # offline example data
    python render.py            # live data
    python -m unittest discover tests

The school holidays are the `SCHOOL` list at the top of `render.py`: add next year's dates there.

## Kindle setup
1. Jailbreak the Kindle (LanguageBreak works up to firmware 5.16.2.1.1).
2. Install USBNetwork for SSH, and set up Wi-Fi.
3. Download kindle-dash: https://github.com/pascalw/kindle-dash/releases
4. Replace its `local/fetch-dashboard.sh` with `kindle/fetch-dashboard.sh` from this repo (edit the URL first).
5. `rsync -vr ./ kindle:/mnt/us/dashboard`, then run `/mnt/us/dashboard/start.sh` on the Kindle.

Weather data by Open-Meteo.com (CC BY 4.0). Powered by TfL Open Data: contains OS data © Crown copyright and database rights 2016, and Geomni UK Map data © and database rights 2019. Bank holidays from GOV.UK (Open Government Licence v3.0).
