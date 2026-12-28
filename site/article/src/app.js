/* The article's interactives. Plain JavaScript, no libraries, and nothing is sent anywhere.
   Every number comes from the exported data in the page. */
(() => {
  'use strict'

  const DATA = JSON.parse(document.getElementById('article-data').textContent)
  const OCTOBERS = 1000
  const INNINGS = 9
  const BREAK_SHARE = 0.2 // of each half inning, spent changing sides
  const ORDINALS = ['1st', '2nd', '3rd', '4th', '5th', '6th', '7th', '8th', '9th']
  const STEP_MS = 160
  const TALL = 130 // pixels, the tallest histogram bar
  const wantsLessMotion = matchMedia('(prefers-reduced-motion: reduce)')

  /* Off by default. Add data-events="on" to <body> and listen for "article:interactive" to count
     completions. The event says which piece and which step, and never what was guessed. */
  function report(name, step) {
    if (document.body.dataset.events !== 'on') return
    document.dispatchEvent(new CustomEvent('article:interactive', { detail: { name, step } }))
  }

  /** Whole points with a sign, such as +23, −11 or 0. */
  function points(value) {
    const whole = Math.round(value)
    if (whole === 0) return '0'
    return whole > 0 ? `+${whole}` : `−${Math.abs(whole)}`
  }

  function percent(chance) {
    if (chance > 0 && chance < 0.01) return 'under 1%'
    return `${Math.round(chance * 100)}%`
  }

  function make(tag, className, text) {
    const element = document.createElement(tag)
    if (className) element.className = className
    if (text !== undefined) element.textContent = text
    return element
  }

  function lock(form, button) {
    form.querySelectorAll('input').forEach((input) => (input.disabled = true))
    button.setAttribute('aria-disabled', 'true') // stays focusable, so keyboard users keep their place
    button.textContent = 'Locked in'
  }

  function isLocked(button) {
    return button.getAttribute('aria-disabled') === 'true'
  }

  function showValue(form, onChange = () => {}) {
    const input = form.querySelector('input[type="range"]')
    const output = form.querySelector('output')
    const update = () => {
      output.textContent = input.value
      onChange(input)
    }
    input.addEventListener('input', update)
    update() // browsers can restore an old value after a reload
    return input
  }

  /** A row of a dot plot: a name, then marks placed by value on a shared scale. */
  function plotRow(scale, name, marks, className = '') {
    const row = make('div', `plot-row ${className}`)
    row.append(make('span', 'plot-name', name))
    const track = make('span', 'plot-track')
    for (const mark of marks) {
      const element = make('i', mark.kind)
      element.style.left = `${scale(mark.at ?? mark.from)}%`
      if (mark.to !== undefined) element.style.width = `${scale(mark.to) - scale(mark.from)}%`
      track.append(element)
    }
    row.append(track)
    return row
  }

  function axisRow(scale, ticks) {
    const row = make('div', 'plot-row plot-axis')
    const track = make('span', 'plot-track')
    for (const tick of ticks) {
      const label = make('span', '', points(tick))
      label.style.left = `${scale(tick)}%`
      track.append(label)
    }
    row.append(make('span', 'plot-name'), track)
    return row
  }

  const between = (low, high) => (value) => ((value - low) / (high - low)) * 100

  /** A guess in baseball terms: how often that gap adds up to one more single. */
  function inSingles(guess) {
    if (guess === 0) return 'That means big moments make no difference.'
    return `That is like giving up one extra single every ${Math.round(DATA.gap.single / guess)} batters.`
  }

  function guessGap(root) {
    const form = root.querySelector('form')
    const button = form.querySelector('button')
    const meaning = form.querySelector('.meaning')
    const input = showValue(form, (slider) => {
      meaning.textContent = inSingles(Number(slider.value))
      slider.setAttribute('aria-valuetext', `${slider.value} points worse. ${meaning.textContent}`)
    })
    form.addEventListener('submit', (event) => {
      event.preventDefault()
      if (isLocked(button)) return
      lock(form, button)
      const { value, low, high } = DATA.gap
      const guess = Number(input.value)
      const off = guess - Math.round(value)
      const scale = between(-6, 62)
      const plot = make('div', 'plot')
      plot.setAttribute('aria-hidden', 'true')
      plot.append(
        plotRow(scale, 'Your guess', [{ kind: 'zero', at: 0 }, { kind: 'mark-guess', at: guess }]),
        plotRow(scale, 'Answer', [
          { kind: 'zero', at: 0 },
          { kind: 'mark-range', from: low, to: high },
          { kind: 'mark-dot', at: value },
        ]),
        axisRow(scale, [0, 20, 40, 60]),
      )
      root.querySelector('.reveal').append(
        make('p', 'answer', `The answer is ${points(value)}, with a 95% range of ${points(low)} to ${points(high)}.`),
        plot,
        make('p', '', `You were ${off} point${off === 1 ? '' : 's'} away. Relievers do about as well in big moments as in small ones.`),
      )
      report('guess-gap', 'locked')
    })
  }

  function champions(root) {
    const form = root.querySelector('form')
    const button = form.querySelector('button')
    form.addEventListener('submit', (event) => {
      event.preventDefault()
      if (isLocked(button)) return
      const picked = form.querySelector('input:checked')
      form.querySelector('.nudge').textContent = picked ? '' : 'Pick a number first.'
      if (!picked) return
      lock(form, button)
      root.querySelector('.reveal').append(...championsReveal(Number(picked.value)))
      report('champions', 'locked')
    })
  }

  function championsReveal(guess) {
    const found = DATA.champions
    const count = found.champions.length
    const scale = between(-60, 100)
    const zero = { kind: 'zero', at: 0 }
    const plot = make('div', 'plot')
    plot.setAttribute('aria-hidden', 'true')
    const ends = make('div', 'plot-ends')
    ends.append(make('span', '', '← Better'), make('span', '', 'Worse →'))
    plot.append(ends)
    for (const team of found.champions) {
      const kind = team.better ? 'mark-dot is-better' : 'mark-dot'
      plot.append(plotRow(scale, `${team.season} ${team.name}`, [zero, { kind, at: team.difference }]))
    }
    plot.append(
      plotRow(scale, 'Their average', [
        { kind: 'mark-chance', from: found.chance_low, to: found.chance_high },
        zero,
        { kind: 'mark-average', at: found.average },
      ], 'is-average'),
      plotRow(scale, '2025 Blue Jays', [
        zero,
        { kind: 'mark-range', from: found.jays_2025.low, to: found.jays_2025.high },
        { kind: 'mark-hollow', at: found.jays_2025.difference },
      ], 'is-apart'),
      make('p', 'plot-note', 'Range too wide to place'),
      axisRow(scale, [-50, 0, 50]),
    )
    const either = Math.round((found.chance_high - found.chance_low) / 2)
    const matched = guess === found.better ? 'You got it.' : `You guessed ${guess}.`
    const table = championsTable(found)
    return [
      make('p', 'answer', `${found.better} of ${count}. ${matched}`),
      make('p', '', 'Big-moment results in the regular season against the other playoff teams of the same year, in wOBA points. Blue dots were better.'),
      plot,
      make('p', '', `On average the champions were ${Math.round(found.average)} points worse. Chance alone allows about ${either} either way, the grey bar on that row. So this measure does not separate champions from other playoff teams. It does not say champions were lucky.`),
      table,
    ]
  }

  function championsTable(found) {
    const details = make('details', 'numbers')
    details.append(make('summary', '', 'See the numbers'))
    const table = make('table')
    const head = table.createTHead().insertRow()
    for (const words of ['Team', 'Against other playoff teams']) {
      const cell = make('th', '', words)
      cell.scope = 'col'
      head.append(cell)
    }
    const body = table.createTBody()
    const jays = found.jays_2025
    const rows = found.champions.map((team) => [`${team.season} ${team.name}`, points(team.difference)])
    rows.push(
      ['Champions’ average', points(found.average)],
      ['2025 Blue Jays', `${points(jays.difference)}, range ${points(jays.low)} to ${points(jays.high)}, too wide to place`],
    )
    for (const [name, value] of rows) {
      const row = body.insertRow()
      const cell = make('th', '', name)
      cell.scope = 'row'
      row.append(cell, make('td', '', value))
    }
    details.append(table)
    return details
  }

  function shortDate(date) {
    return new Date(`${date}T12:00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
  }

  /** One made-up October: which of the games are lost, each by its own chance. */
  function playOctober() {
    return DATA.games.map((game) => Math.random() < game.chance_lost)
  }

  const countLost = (october) => october.filter(Boolean).length

  function replay(root) {
    const rounds = DATA.series.map((series) => roundRow(root.querySelector('.rounds'), series))
    const playOne = root.querySelector('.play-one')
    const form = root.querySelector('form')
    const input = showValue(form)
    const results = DATA.games.map((game, place) => {
      const item = make('li')
      const result = make('strong', '', '')
      item.append(
        make('span', 'game-name', `${shortDate(game.date)}, ${game.opponent}`),
        make('span', 'game-odds', `Led by ${game.lead}. Chance of losing: ${percent(game.chance_lost)}`),
        result,
      )
      rounds.find(({ series }) => series.games.some(({ led }) => led === place)).list.append(item)
      return { item, result }
    })
    playOne.addEventListener('click', () => {
      if (isLocked(playOne)) return
      showOctober(root, playOne, results, rounds)
    })
    form.addEventListener('submit', (event) => {
      event.preventDefault()
      const button = form.querySelector('button')
      const isFirst = !input.disabled
      input.disabled = true
      button.textContent = 'Run another 1,000'
      runMany(root.querySelector('.reveal'), Number(input.value))
      if (isFirst) report('replay', 'locked')
    })
  }

  function roundRow(root, series) {
    const row = make('section', 'round')
    const score = make('span', 'round-score')
    const title = make('h4', '', `${series.name}, ${series.opponent}`)
    const list = make('ol', 'games')
    const top = make('div', 'round-top')
    top.append(title, score)
    const flip = make('p', 'flip', '')
    row.append(top, list, flip)
    root.append(row)
    return { series, score, list, flip }
  }

  /**
   * One round in order, stopping once a team has the wins it needs. A replay can tie the ALDS 2-2,
   * but the real one had no Game 5, so the model has no chance for it: a coin flip decides.
   */
  function playRound({ name, opponent, needed, games }, october, isHeads) {
    let [won, lost] = [0, 0]
    const unplayed = []
    for (const { led, won: reallyWon } of games) {
      if (Math.max(won, lost) === needed) {
        if (led !== null) unplayed.push(led)
      } else if (led === null ? reallyWon : !october[led]) won += 1
      else lost += 1
    }
    const isFlipped = Math.max(won, lost) < needed
    if (isFlipped && isHeads) won += 1
    else if (isFlipped) lost += 1
    return { name, opponent, won, lost, unplayed, isFlipped, isWon: won === needed }
  }

  /** How far the Jays get. Only the games they led can change. */
  function playRounds(october, isHeads) {
    const rounds = []
    let ending = ''
    for (const series of DATA.series) {
      const round = playRound(series, october, isHeads)
      if (ending) {
        const all = series.games.map(({ led }) => led).filter((led) => led !== null)
        rounds.push({ words: 'Not reached', unplayed: all })
        continue
      }
      const score = `${Math.max(round.won, round.lost)}-${Math.min(round.won, round.lost)}`
      const flip = round.isFlipped ? `Game 5, by coin flip: ${round.isWon ? '✓ Won' : '✕ Lost'}. The real series ended in four, so the model has no chance for it.` : ''
      rounds.push({ words: `${round.isWon ? 'Won' : 'Lost'} ${score}`, unplayed: round.unplayed, flip })
      if (!round.isWon) ending = `The ${round.opponent} knock the Jays out in the ${round.name}.`
    }
    if (rounds.at(-1).words.startsWith('Lost')) ending = `The Jays lose the World Series ${rounds.at(-1).words.slice(5)}.`
    return {
      rounds,
      ending: ending || `The Jays win the World Series ${rounds.at(-1).words.slice(4)}!`,
      isShort: rounds.some(({ unplayed }) => unplayed.length),
    }
  }

  async function showOctober(root, button, results, rounds) {
    const tally = root.querySelector('.tally')
    const october = playOctober()
    button.setAttribute('aria-disabled', 'true')
    const ending = root.querySelector('.ending')
    const story = playRounds(october, Math.random() < 0.5)
    tally.textContent = ''
    ending.textContent = ''
    for (const { score, flip } of rounds) score.textContent = flip.textContent = ''
    for (const { item, result } of results) {
      delete item.dataset.result
      item.classList.remove('is-unplayed')
      result.textContent = ''
    }
    for (const [place, { item, result }] of results.entries()) {
      if (!wantsLessMotion.matches) await new Promise((done) => setTimeout(done, STEP_MS))
      item.dataset.result = october[place] ? 'lost' : 'won'
      result.textContent = october[place] ? '✕ Lost' : '✓ Won'
    }
    story.rounds.forEach(({ words, unplayed, flip = '' }, n) => {
      rounds[n].score.textContent = words
      rounds[n].flip.textContent = flip
      unplayed.forEach((place) => results[place].item.classList.add('is-unplayed'))
    })
    ending.textContent = story.ending
    tally.textContent = `This October: ${countLost(october)} of ${october.length} lost from ahead. In real life, the Jays lost ${DATA.replay.main.lost}, and the World Series in seven.${story.isShort ? ' Faded games would not have been played, but still count here.' : ''}`
    button.setAttribute('aria-disabled', 'false')
    button.textContent = 'Play another October'
    report('replay', 'played-one')
  }

  function runMany(reveal, guess) {
    const { main, 'no control': other } = DATA.replay
    const tally = new Array(main.games + 1).fill(0)
    for (let i = 0; i < OCTOBERS; i += 1) tally[countLost(playOctober())] += 1
    const many = tally.slice(main.lost).reduce((sum, count) => sum + count, 0)
    reveal.replaceChildren(
      make('p', 'answer', `Four or more were lost in ${many} of ${OCTOBERS.toLocaleString('en-US')} Octobers, about ${Math.round((many / OCTOBERS) * 10)} in 10. You guessed ${guess} in 10.`),
      histogram(tally, main.lost),
      make('p', '', `The exact chance is ${percent(main.this_many_or_more)}. The model expects ${main.expected.toFixed(1)} losses from these 12 games, and the Jays had ${main.lost}.`),
      make('p', 'fine', `These chances allow for how many relievers each game ended up using. Leave that out and the exact chance is ${percent(other.this_many_or_more)}, with ${other.expected.toFixed(1)} losses expected. Neither version can say whether the bullpen was good or bad.`),
    )
  }

  function histogram(tally, actual) {
    const most = Math.max(...tally)
    const last = Math.max(tally.findLastIndex((count) => count > 0), 8)
    const figure = make('div', 'histogram')
    figure.setAttribute('aria-hidden', 'true')
    tally.slice(0, last + 1).forEach((count, lost) => {
      const column = make('div', lost >= actual ? 'column is-many' : 'column')
      const fill = make('i')
      fill.style.height = `${(count / most) * TALL}px`
      column.append(make('small', '', String(count)), fill, make('span', '', String(lost)))
      if (lost === actual) column.append(make('b', '', '▲ Jays'))
      figure.append(column)
    })
    const wrap = make('div')
    wrap.append(figure, make('p', 'histogram-axis', 'Games lost, out of 12. Yellow is four or more.'))
    return wrap
  }

  /**
   * Where the game would be. Each half inning has none, one and two outs, then a short break with
   * all three lit while the sides change: 'Mid 5th' after the top, 'End 5th' after the bottom.
   */
  function gameClock(share) {
    if (share >= 1) return { half: 'Final', place: '', outs: 3 }
    const halves = share * INNINGS * 2
    const half = Math.floor(halves)
    const isTop = half % 2 === 0
    const isLast = half === INNINGS * 2 - 1
    const outs = Math.min(3, Math.floor(((halves - half) / (1 - BREAK_SHARE)) * 3))
    const words = outs === 3 && !isLast ? ['Mid', 'End'] : ['Top', 'Bottom']
    return { half: words[isTop ? 0 : 1], place: ORDINALS[Math.floor(half / 2)], outs }
  }

  function scorebug() {
    const bug = make('div', 'scorebug')
    bug.setAttribute('aria-hidden', 'true')
    const [half, place] = [make('span', 'half'), make('b')]
    const outs = make('span', 'outs')
    const lights = [1, 2, 3].map(() => make('i'))
    outs.append(...lights, 'outs')
    bug.append(half, place, outs)
    const show = (share) => {
      const clock = gameClock(share)
      half.textContent = clock.half
      place.textContent = clock.place
      bug.classList.toggle('is-final', share >= 1)
      lights.forEach((light, n) => light.classList.toggle('is-lit', n < clock.outs))
    }
    return { bug, show }
  }

  /** Reading progress as a ball game: the scorebug, and nine innings filling along the top bar. */
  function readingProgress(bar, article) {
    const innings = make('div', 'innings')
    innings.setAttribute('aria-hidden', 'true')
    for (let n = 0; n < INNINGS; n += 1) {
      const inning = make('i')
      inning.style.setProperty('--inning', n)
      innings.append(inning)
    }
    const { bug, show } = scorebug()
    bar.append(bug, innings)
    const update = () => {
      const end = article.getBoundingClientRect().bottom + window.scrollY - window.innerHeight
      const share = Math.min(1, Math.max(0, window.scrollY / Math.max(1, end)))
      show(share)
      innings.style.setProperty('--read', (share * INNINGS).toFixed(3))
    }
    window.addEventListener('scroll', update, { passive: true })
    new ResizeObserver(update).observe(article)
    window.addEventListener('resize', update)
    update()
  }

  /** Chart 3: point at, tap, or step through teams with the arrow keys. */
  function teamChart(figure) {
    const area = figure.querySelector('.drawings')
    const readout = figure.querySelector('.readout')
    const { teams } = DATA
    let current = -1
    area.tabIndex = 0
    area.setAttribute('role', 'group')
    area.setAttribute('aria-label', 'All 30 teams. Use the up and down arrow keys to read each one.')
    function show(place) {
      if (place === current) return
      current = place
      area.querySelectorAll('[data-team]').forEach((row) =>
        row.classList.toggle('is-picked', Number(row.dataset.team) === place))
      const team = teams[place]
      readout.textContent = `${team.name}: ${points(team.gap)}, range ${points(team.low)} to ${points(team.high)}. Rank ${team.rank} of ${teams.length}, where 1 is the biggest drop-off.`
    }
    const pick = (event) => {
      const row = event.target.closest('[data-team]')
      if (row) show(Number(row.dataset.team))
    }
    area.addEventListener('pointerover', pick)
    area.addEventListener('click', pick)
    area.addEventListener('keydown', (event) => {
      const step = { ArrowDown: 1, ArrowUp: -1 }[event.key]
      if (!step) return
      event.preventDefault()
      show(Math.min(teams.length - 1, Math.max(0, current + step)))
    })
  }

  const PIECES = { 'guess-gap': guessGap, champions, replay }
  document.querySelectorAll('[data-interactive]').forEach((root) => PIECES[root.dataset.interactive](root))
  document.querySelectorAll('[data-chart="chart-3-all-teams"]').forEach(teamChart)
  readingProgress(document.querySelector('.bar'), document.querySelector('article'))
})()
