# SpongeBob tracker

A free episode tracker for SpongeBob SquarePants, The Patrick Star Show, Kamp Koral, the movies, specials and shorts. Tick off what you've watched, see your stats, and get new episodes automatically as the wiki adds them.

It's one HTML file (plus an app manifest, icons and a small offline helper) with no build step, no framework and no server.

## Why I made it

I originally built this just for myself. I like tracking things, and I'd been logging my SpongeBob watch-through in a spreadsheet. Turning that into a proper website seemed like a good exercise. Once it worked, I cleaned it up so anyone else can use it too.

## Features

- Every episode with title cards, screenshots and a link to its wiki page
- Pick which shows you want to track
- New and announced episodes appear automatically, including ones that have already aired outside the US
- Play shorts right on their card
- Stats: progress per show and season, watching over time, episodes per month, and how long each season took
- Light and dark theme
- Works on phone and computer, and installs as an app on Android, iPhone and desktop
- Backup file export and import, plus a CSV download
- Optional sync between devices through a secret GitHub gist

## Premiere calendar

The Calendar tab shows every premiere the wiki lists, in the US and abroad. Pick a country and time to see when it airs in your own time zone, then add it to Google Calendar or download an `.ics` file. US premiere times come from the episode pages. You can also enter a date and time yourself, for air dates announced before the wiki has them.

`calendar.ics` holds upcoming US premieres (timed when the wiki lists a US time) and `calendar-all.ics` every country's, as calendars you can subscribe to. A GitHub Action (`.github/workflows/calendar.yml`) rebuilds it from the wiki every 6 hours with `scripts/build_calendar.py`, so new air dates show up in subscribed calendars by themselves.

Optional: add a repository secret named `DISCORD_WEBHOOK` (a webhook URL for a channel in a server you manage) and the Action also posts newly listed air dates there.

## Where your data lives

Your progress is saved in your own browser's local storage. There's no account, and nothing is sent anywhere unless you turn on sync. Each browser keeps its own copy, so use **Settings → Download backup file** now and then. Clearing your browser's site data deletes your progress.

Sync is optional. You paste a GitHub token that only has the `gist` permission, and your progress is kept in a secret gist on your own account. Secret gists aren't listed or searchable, but anyone with the exact link can open one, so the app only stores watch progress there. The token stays in your browser.

## How it works

- Episode lists come live from the [Encyclopedia SpongeBobia](https://spongebob.fandom.com/) MediaWiki API and are cached in the browser.
- Title cards and screenshots load straight from the wiki's image server.
- Short videos are the YouTube videos the wiki embeds. They play through `youtube-nocookie.com`, and only after you press play.

## Run it yourself

Open `index.html` through any static web server, for example:

```bash
python3 -m http.server 8765
```

Or fork this repository and turn on **Settings → Pages** (branch `main`, folder `/`).

## Credits

Episode data, title cards and screenshots come from Encyclopedia SpongeBobia on Fandom, under [CC BY-SA](https://www.fandom.com/licensing).

This is an unofficial fan project, not affiliated with Nickelodeon, Paramount or Fandom. SpongeBob SquarePants is a trademark of Viacom International Inc.

## License

The code is MIT licensed; see [LICENSE](LICENSE). The wiki content it shows keeps its own license.
