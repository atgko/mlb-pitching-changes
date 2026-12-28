# Did the Blue Jays bullpen choke when it mattered?

It felt that way. In Game 7, Jeff Hoffman was two outs from Toronto's first World Series title since 1993 when Rojas tied it with a homer. A round earlier, Brendon Little faced three batters in the 8th inning of ALCS Game 5: a tying homer, then two walks that both scored. In April, Hoffman [lost the closer job](https://www.mlb.com/news/blue-jays-remove-jeff-hoffman-as-closer) after three blown saves, and Little opened 2026 with a 24.55 ERA over five outings and was [sent to Triple-A](https://www.mlb.com/news/brendon-little-optioned-to-triple-a-by-blue-jays).

Yet the 2026 bullpen ranked 7th in the league in ERA. The bigger problem that year was the bats: the Jays went from 4th in runs per game to 30th. So why do the bullpen collapses stick? Is this a bullpen that wilts under pressure, or a good one with a few very visible bad stretches?

I'm a Jays fan, so I wanted a real answer. I wrote my rules down before looking at any results.

## What counts as a big moment?

Baseball calls it leverage: how much the next batter can swing the team's chance of winning. A bases-loaded at-bat in the 9th of a tie game is a big one, whereas the 5th inning of a 9-1 game is a small one. I called a moment big when it was at least 1.5 times the average, and small when it was under 0.85. The win chances behind those numbers come from the 2015 to 2024 seasons, so neither Jays season helped build them.

## Why not just count blown leads?

Because every team blows leads. League-wide, a reliever protecting a lead loses it on about 2.8% of the batters he faces. And managers choose their relievers for big moments, so the two groups of pitchers are not the same.

So I used a forecast: for each of about 715,000 batters faced by relievers from 2015 to 2025, I estimated the expected result for that hitter against that pitcher, using their ratings, whether they were a lefty or a righty, the park they played in, and how the league was pitching that day. The result is measured in wOBA (weighted on-base average), which credits each outcome by what it is worth: a homer more than a single, a walk less. The average against relievers in this study is about .305, and I count differences in points, where one point is 0.001.

Then I asked one question: do relievers miss their forecast by more in big moments than in small ones? A positive gap means they were worse when it mattered.

**[COLLAPSIBLE: Methods for the curious]** Closed by default. Contents: data and exclusions (Retrosheet, 2015 to 2026, intentional walks, bunts, pitchers batting and position players pitching left out); how ratings are built (earlier dates only, old seasons faded, small samples pulled toward average, each season predicted from the others); leverage is not an input; ten calibration groups all within 6 points; the 95% range comes from 2,000 resamples of whole games; one primary test and ten secondary tests with a Holm correction; planted gaps of 0, 25 and 50 came back as 0, 26 and 51; not fully blind, because I had already seen the Jays' bullpen ERA and October record; the model behind the pull-timing numbers missed one target (its predictions were too confident, with a calibration slope of about 0.8 against a target of 0.9 to 1.1), and the big-moments study does not depend on that part.

**[INTERACTIVE 2: Guess the gap]** Before the reveal, a slider from 0 to 60 points: how much worse do relievers get in big moments? Lock in the guess, then the chart below draws and shows how close the reader was.

## The league answer: about zero

Across 2015 to 2025 the league gap was -1 point, with a 95% range of -3 to +2. No step of the leverage curve is more than 4 points from expected, and 2026 agrees.

**[CHART 1: The leverage curve]** Leverage bands on the x axis, observed minus expected wOBA in points on the y axis, a flat line hugging zero with a shaded range. Also marks the 0.85 and 1.5 cutoffs and pins a few plain examples along the axis (for example "5th inning, 9-1 game" at the low end and "9th inning, tie game, bases loaded" at the high end). Label: "Relievers don't get worse as the stakes rise."

## Where the Jays land

- **Jays vs. the other 29 teams, 2025 and 2026 (the one primary test):** -11 points, range -43 to +23. Negative means better in big moments.
- **2025 alone:** -26 (range -79 to +25). **2026 alone:** +3 (range -41 to +48).

The range runs from 43 points better than other teams to 23 points worse, and zero is inside it, so the data can't tell the Jays apart from anyone else. Here is the honest part. Before I looked at any results, I checked how big a gap two seasons of Jays data could reliably detect. The answer was about 49 points, above the 30 I had set as my limit. So I can't say the Jays were fine, only that nothing big showed up. A smaller problem could still be hiding in there.

**[CHART 2: How big a gap could two seasons reveal?]** One horizontal bar for the Jays' range (-43 to +23) set against the 49 point detectable size and the 30 point limit. Label: "The question is bigger than the data."

The Jays rank 23rd of 30, where 1st is the biggest drop-off in big moments. That sounds bad, but about 87% of the spread between teams is what chance alone would give. A team's gap barely repeats: its odd-numbered games against its even-numbered games correlate at 0.07, and one season against the next at -0.05. So the rank says very little.

**[CHART 3: All 30 teams]** A dot plot of every team's gap with its range, the Jays highlighted, and a grey band for what chance alone produces. Hover or tap a team for its numbers.

**[INTERACTIVE 3: Do champions have the best big-moment bullpens?]** Eleven teams won a title from 2015 to 2025. Pick how many came in with a better big-moment bullpen than the other playoff teams that year (0 to 11), then reveal: three of 11. The reveal is a dot plot of the 11 champions' gaps against the other playoff teams of the same year, with the chance band shaded and the 2025 Jays as a hollow marker with their full range and the label "range too wide to place." The champions were 13 points worse, and chance alone allows 15 either way. This measure doesn't separate them from other playoff teams.

## October 2025

The Jays went 10-8. They led when the starter left in 12 of 18 games and won 8 of them. An average team wins about 8.6 from the same spots, allowing for the score, inning, runners, hitters and relievers used. That makes the Jays 0.94 times expected, with a range of 0.56 to 1.31. It's an ordinary result.

But four of the eight losses began with a lead. For other postseason teams since 2015 that share was 17% (74 of 432), and no other team had four. It sounds terrible, and it's the weaker number I found. The Jays were ahead when the starter left in 67% of their games, against 44% for other postseason teams, and the adjusted expectation puts the losses from ahead at about 3.4 of 12. The Jays had 4.

**[INTERACTIVE 4: Replay the October]** Twelve games from ahead, each with its own chance of being lost, taken from the model. Click "Play one October" to see how many slip away, then "Run 1,000" to build the histogram, with a marker at the Jays' 4. Show how often a team in this spot loses four or more.

**[CHART 4: The four losses]** Win probability through each game, with the lead change marked. Oct 7 at the Yankees (Judge tied it off Varland in the 4th, Chisholm put them ahead off Varland in the 5th). Oct 17 at the Mariners (Raleigh tied it off Little in the 8th, Suárez hit a grand slam off Domínguez). Oct 27 at the Dodgers, 18 innings (Freeman won it off Little). Nov 1, Game 7 (Rojas tied it off Hoffman in the 9th, Smith won it in the 11th off Bieber).

Little appears in two of the four. That is a fact about two plate appearances, not evidence about him. The second came in the 18th inning of a tied game, and five other pitchers also gave up a tying or go-ahead run in these games.

Relievers did lose 6 leads against 2.3 expected. Alone, that looks unusual (p-value 0.045). After correcting for the ten comparisons I made, it isn't (0.45).

## What this can't show

- **That nothing was wrong with the Jays.** A modest problem could hide below 49 points.
- **Whether the October bullpen was good or bad.** It was 18 games.
- **Anything about one pitcher.** Hoffman's three blown saves and Little's 3.2 innings are too few batters to tell skill from luck.
- **Why a manager made a call.** The data shows when a pitcher came out, not why.

## So did the bullpen choke?

I found no evidence it did. Relievers around the league pitch about as well when the game is on the line as when it isn't, and the Jays look like one more dot in that crowd.

People forget that Jeff Hoffman was lights out in the 2025 playoffs heading into Game 7. Before the blown save, he had a 0.82 ERA and 16 strikeouts in 11 innings across nine appearances (his full postseason line [finished at a 1.46 ERA](https://www.thescore.com/mlb/news/3384825)). Any manager sends that closer out for the 9th inning of Game 7.

Relievers give up runs. That's expected and ordinary. The same ordinary outcomes just cost more when they land in the 9th inning of Game 7. That's just baseball.

## Where this started

This began with a different question: do the Jays pull their starters too early? I compared about 47,000 starts from 2015 to 2025 with when the average manager would have pulled in the same spot. The Jays came out average. The Rays pull their starters about one batter sooner than the typical manager would in the same spot, while the White Sox waited a bit less than a batter longer.

## Check it yourself

The code, the saved tables and the rules are in the repo: [github.com/atgko/mlb-pitching-changes](https://github.com/atgko/mlb-pitching-changes). The pre-registration (`PREREG.md`), the range-width check (`FEASIBILITY.md`) and the results (`RESULTS.md`) are in `docs/leverage-study`. To rebuild the results and charts, run `uv run python scripts/leverage_study.py`.

I built this with Claude Code. I set the questions and the rules, and it wrote the code. This is independent analysis, not an MLB product.

## Data notice

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".
