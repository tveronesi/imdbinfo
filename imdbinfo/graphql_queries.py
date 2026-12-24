# MIT License
# Copyright (c) 2025 tveronesi+imdbinfo@gmail.com
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""GraphQL query documents used by :mod:`imdbinfo.services`."""

MOVIE_QUERY = """
query Title($id: ID!) {
  title(id: $id) {

    # ── Core identity ────────────────────────────────────────────────────────
    id
    canonicalUrl
    isAdult
    isWGAVerified

    titleText {
      text
    }
    originalTitleText {
      text
    }
    titleType {
      id
      text
      canHaveEpisodes
      isSeries
      isEpisode
      categories {
        id
        text
      }
      displayableProperty {
        value {
          plainText
        }
      }
    }
    releaseYear {
      year
      endYear
    }

    # ── Rating summary ───────────────────────────────────────────────────────
    ratingsSummary {
      aggregateRating
      voteCount
      topRanking {
        id

        rank
      }
    }

    # ── Certificate / age rating ─────────────────────────────────────────────
    certificate {
      id
      rating
      ratingReason
      country {
        id
        text
      }
      ratingsBody {
        id
        text
      }
    }
    certificates(first: 100) {
      edges {
        node {
          id
          rating
          ratingReason
          country {
            id
            text
          }
          ratingsBody {
            id
            text
          }
          attributes {
            id
            text
          }
        }
      }
    }

    # ── Runtime ──────────────────────────────────────────────────────────────
    runtime {
      id
      seconds
      displayableProperty {
        value {
          plainText
        }
      }
    }
    runtimes(first: 20) {
      edges {
        node {
          id
          seconds
          country {
            id
            text
          }
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
      }
    }

    # ── Primary image ─────────────────────────────────────────────────────────
    primaryImage {
      id
      type
      url
      width
      height
    }

    # ── Plot ──────────────────────────────────────────────────────────────────
    plot {
      id
      plotText {
        plainText
        plaidHtml
      }
      language {
        id
        text
      }
    }
    plots(first: 10) {
      edges {
        node {
          id
          plotType
          plotText {
            plainText
            plaidHtml
          }
          language {
            id
            text
          }
        }
      }
    }

    # ── Genres ────────────────────────────────────────────────────────────────
    titleGenres {
      genres {
        genre {
          text
        }

      }
    }
    genres {
      genres {
        text
      }
    }

    # ── Meta ─────────────────────────────────────────────────────────────────
    meta {
      canonicalId
      publicationStatus
    }

    # ── Meter ranking ────────────────────────────────────────────────────────
    meterRank {
      currentRank
      meterType
      rankChange {
        changeDirection
        difference
      }
    }

    # ── Release date(s) ──────────────────────────────────────────────────────
    releaseDate {
      day
      month
      year
      country {
        id
        text
      }
      displayableProperty {
        value {
          plainText
        }
      }
    }
    releaseDates(first: 20) {
      edges {
        node {
          day
          month
          year
          country {
            id
            text
          }
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
      }
      pageInfo {
        hasNextPage
        endCursor
      }
      total
    }

    # ── Production status ────────────────────────────────────────────────────
    productionStatus {
      currentProductionStage {
        id
        text
      }
      productionStatusHistory {
        date
        status {
          id
          text
        }
        stage {
          id
          text
        }
      }
    }

    # ── Countries of origin ──────────────────────────────────────────────────
    countriesOfOrigin {
      countries {
        id
        text
        displayableProperty {
          value {
            plainText
          }
        }
      }
    }

    # ── Spoken languages ─────────────────────────────────────────────────────
    spokenLanguages {
      spokenLanguages {
        id
        text
        displayableProperty {
          value {
            plainText
          }
        }
      }
    }

    # ── Filming locations ────────────────────────────────────────────────────
    filmingLocations(first: 10) {
      edges {
        node {
          id
          text
          interestScore {
            usersInterested
            usersVoted
          }
          displayableProperty {
            qualifiersInMarkdownList {
              plainText
            }
            value {
              plainText
            }
          }
        }
      }
      total
    }

    # ── Interests (topics / genres) ──────────────────────────────────────────
    interests(first: 20) {
      edges {
        node {
          id
          primaryText {
            text
          }
        }
      }
    }

    # ── Principal credits ────────────────────────────────────────────────────
    principalCreditsV2 {
      credits {
        id
        name {
          id
          nameText {
            text
          }
        }
        creditedRoles(first: 10) {
          edges {
            node {
              id
              text
              category {
                id
                categoryId
                text
              }
              characters(first: 5) {
                edges {
                  node {
                    name
                  }
                }
              }
            }
          }
        }
      }
      grouping {
        id
        groupingId
        text
      }
      totalCredits
    }

    # ── Full credits ─────────────────────────────────────────────────────────
    credits(first: 250) {
      edges {
        node {
          __typename
          name {
            id
            nameText {
              text
            }
          }
          category {
            id
            categoryId
            text
            language {
              id
              text
            }
          }
          ... on Cast {
            characters {
              name
            }
            attributes {
              text
            }
          }
          ... on Crew {
            jobs {
              text
            }
          }
        }
      }
      total
    }

    # ── Cast / crew sections (above-the-fold) ────────────────────────────────
    castPageTitle: principalCreditsV2 {
      credits {
        id
        name {
          id
          nameText {
            text
          }
        }
        creditedRoles(first: 10) {
          edges {
            node {
              text
              characters(first: 5) {
                edges {
                  node {
                    name
                  }
                }
              }
            }
          }
        }
      }
    }

    # ── Award nominations ─────────────────────────────────────────────────────
    awardNominations(first: 100) {
      edges {
        node {
          id
          isWinner
          award {
            id
            text
            eventEdition {
              id
              year
              event {
                id
                text
              }
            }
          }
          category {
            text
          }
          notes {
            plainText
          }
          winAnnouncementDate {
            date
          }
          forEpisodes {
            id
            titleText {
              text
            }
          }
          forSongTitles
        }
      }
      total
    }
    wins: awardNominations(first: 1, filter: { wins: WINS_ONLY }) {
      total
    }
    nominationsExcludeWins: awardNominations(
      first: 1
      filter: { wins: EXCLUDE_WINS }
    ) {
      total
    }
    prestigiousAwardSummary {
      nominations
      wins
      awardNomination {
        id
        isWinner
        award {
          id
          text
        }
        category {
          text
        }
      }
    }

    # ── Reviews ───────────────────────────────────────────────────────────────
    reviews(first: 5) {
      edges {
        node {
          id
          spoiler
          authorRating
          submissionDate
          language
          author {
            nickName
            userId
          }
          summary {
            originalText
          }
          text {
            originalText {
              plaidHtml
            }
          }
          helpfulness {
            upVotes
            downVotes
            score
          }
        }
      }
      total
    }
    reviewSummary {
      overall {
        short { value { plainText } }
        medium { value { plainText } }
      }
      positive {
        short { value { plainText } }
        medium { value { plainText } }
      }
      negative {
        short { value { plainText } }
        medium { value { plainText } }
      }
    }

    # ── Metacritic ────────────────────────────────────────────────────────────
    metacritic {
      url
      metascore {
        score
        reviewCount
      }
      reviews(first: 5) {
        edges {
          node {
            site
            url
            score
            reviewer
            quote {
              value
            }
          }
        }
      }
    }

    # ── Trivia ─────────────────────────────────────────────────────────────────
    trivia(first: 5) {
      edges {
        node {
          id
          isSpoiler
          interestScore {
            usersInterested
            usersVoted
          }
          displayableArticle {
            body {
              plaidHtml
              plainText
            }
          }
          text {
            plaidHtml
            plainText
          }
        }
      }
      total
    }

    # ── Goofs ─────────────────────────────────────────────────────────────────
    goofs(first: 5) {
      edges {
        node {
          id
          isSpoiler
          interestScore {
            usersInterested
            usersVoted
          }
          displayableArticle {
            body {
              plaidHtml
              plainText
            }
          }
          text {
            plaidHtml
            plainText
          }
        }
      }
      total
    }

    # ── Quotes ────────────────────────────────────────────────────────────────
    quotes(first: 5) {
      edges {
        node {
          id
          isSpoiler
          language {
            id
            text
          }
          interestScore {
            usersInterested
            usersVoted
          }
          lines {
            stageDirection
            text
            characters {
              character
              name {
                id
                nameText {
                  text
                }
              }
            }
          }
        }
      }
      total
    }

    # ── Crazy credits ─────────────────────────────────────────────────────────
    crazyCredits(first: 5) {
      edges {
        node {
          id
          interestScore {
            usersInterested
            usersVoted
          }
          displayableArticle {
            body {
              plaidHtml
              plainText
            }
          }
          text {
            plaidHtml
            plainText
          }
        }
      }
    }

    # ── Alternate versions ────────────────────────────────────────────────────
    alternateVersions(first: 10) {
      edges {
        node {
          displayableArticle {
            body {
              plaidHtml
              plainText
            }
          }
          text {
            plaidHtml
            plainText
          }
        }
      }
      total
    }

    # ── Connections to other titles ───────────────────────────────────────────
    connections(first: 10) {
      edges {
        node {
          associatedTitle {
            id
            titleText {
              text
            }
            releaseYear {
              year
            }
          }
          category {
            id
            text
          }
          description {
            plainText
          }
        }
      }
    }

    # ── Parents guide ─────────────────────────────────────────────────────────
    parentsGuide {
      categories {
        category {
          id
          text
        }
        guideItems(first: 10) {
          edges {
            node {
              id
              isSpoiler
              text {
                plaidHtml
                plainText
              }
            }
          }
        }
        severity {
          id
          text
          votedFor
          voteType
        }
        severityBreakdown {
          id
          text
          votedFor
          voteType
        }
        totalSeverityVotes
      }
    }

    # ── Keywords ──────────────────────────────────────────────────────────────
    keywords(first: 10) {
      edges {
        node {
          keyword {
            id
            text {
              text
            }
          }
          interestScore {
            usersInterested
            usersVoted
          }
        }
      }
      total
    }

    # ── Taglines ──────────────────────────────────────────────────────────────
    taglines(first: 10) {
      edges {
        node {
          displayableProperty {
            value {
              plainText
            }
          }
          text
        }
      }
      total
    }

    # ── Soundtrack ────────────────────────────────────────────────────────────
    soundtrack(first: 10) {
      edges {
        node {
          id
          text
          comments {
            plaidHtml
            plainText
          }
          displayableArticle {
            body {
              plaidHtml
              plainText
            }
          }
        }
      }
      total
    }

    # ── AKAs ──────────────────────────────────────────────────────────────────
    akas(first: 10) {
      edges {
        node {
          text
          country {
            id
            text
          }
          language {
            id
            text
          }
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
      }
      total
    }

    # ── Company credits ───────────────────────────────────────────────────────
    companyCredits(first: 100) {
      edges {
        node {
          company {
            id
            companyText {
              text
            }
          }
          category {
            id
            text
          }
          countries {
            id
            text
          }
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
          yearsInvolved {
            year
            endYear
          }
        }
      }
      total
    }

    # ── Technical specifications ──────────────────────────────────────────────
    technicalSpecifications {
      soundMixes {
        items {
          id
          text
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
        total
      }
      colorations {
        items {
          id
          text
          conceptId
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
        total
      }
      aspectRatios {
        items {
          aspectRatio
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
        total
      }
      cameras {
        items {
          camera
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
        total
      }
      laboratories {
        items {
          laboratory
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
        total
      }
      filmLengths {
        items {
          filmLength
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
        total
      }
      negativeFormats {
        items {
          negativeFormat
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
        total
      }
      printedFormats {
        items {
          printedFormat
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
        total
      }
      processes {
        items {
          process
          attributes {
            id
            text
          }
          displayableProperty {
            value {
              plainText
            }
          }
        }
        total
      }
    }

    # ── Box office ────────────────────────────────────────────────────────────
    productionBudget {
      budget {
        amount
        currency
      }
    }
    lifetimeGross(boxOfficeArea: DOMESTIC) {
      total {
        amount
        currency
      }
    }
    openingWeekendGross(boxOfficeArea: DOMESTIC) {
      gross {
        total {
          amount
          currency
        }
      }
      boxOfficeAreaType {
        id
        text
      }
      weekendStartDate
      weekendEndDate
      theaterCount
    }
    worldwideGross: lifetimeGross(boxOfficeArea: WORLDWIDE) {
      total {
        amount
        currency
      }
    }

    # ── External links ────────────────────────────────────────────────────────
    externalLinks(first: 20) {
      edges {
        node {
          url
          label
          externalLinkCategory {
            id
            text
          }
        }
      }
      total
    }

    # ── Images ────────────────────────────────────────────────────────────────
    images(first: 5) {
      edges {
        node {
          id
          url
          width
          height
          type
        }
      }
      total
    }

    # ── Videos ────────────────────────────────────────────────────────────────
    primaryVideos(first: 5) {
      edges {
        node {
          id
          contentType {
            id
            displayName {
              value
            }
          }
          runtime {
            value
          }
          name {
            value
          }
          description {
            value
          }
          createdDate
          thumbnail {
            url
            width
            height
          }
        }
      }
    }

    # ── Engagement statistics ──────────────────────────────────────────────────
    engagementStatistics {
      watchlistStatistics {
        totalCount
      }
    }

    # ── Series info (if episode) ──────────────────────────────────────────────
    series {
      series {
        id
        titleText {
          text
        }
        originalTitleText {
          text
        }
        releaseYear {
          year
          endYear
        }
      }
      episodeNumber {
        episodeNumber
        seasonNumber
      }
      displayableEpisodeNumber {
        displayableSeason {
          text
        }
        episodeNumber {
          text
        }
      }
      nextEpisode {
        id
        titleText {
          text
        }
      }
      previousEpisode {
        id
        titleText {
          text
        }
      }
    }

    # ── Episodes (if series) ───────────────────────────────────────────────────
    episodes {
      isOngoing
      episodes(first: 50) {
        edges {
          node {
            id
            titleText {
              text
            }
            releaseYear {
              year
            }
            ratingsSummary {
              aggregateRating
              voteCount
            }
          }
        }
        total
      }
      displayableSeasons(first: 100) {
        edges {
          node {
            season
            text
          }
        }
      }
      displayableYears(first: 100) {
        edges {
          node {
            year
            text
          }
        }
      }
    }

    # ── Storyline summaries / outlines / synopses ─────────────────────────────
    summaries: plots(first: 5, filter: { type: [SUMMARY] }) {
      edges {
        node {
          id
          plotText {
            plainText
            plaidHtml
          }
        }
      }
    }
    outlines: plots(first: 5, filter: { type: [OUTLINE] }) {
      edges {
        node {
          id
          plotText {
            plainText
          }
        }
      }
    }
    synopses: plots(first: 2, filter: { type: [SYNOPSIS] }) {
      edges {
        node {
          id
          plotText {
            plainText
            plaidHtml
          }
        }
      }
    }

    # ── Can rate ──────────────────────────────────────────────────────────────
    canRate {
      isRatable
    }

  }
}
"""

AWARDS_QUERY = """
query TitleAwards($id: ID!, $after: ID) {
  title(id: $id) {
    id
    awardNominations(first: 250, after: $after) {
      total
      pageInfo {
        hasNextPage
        endCursor
      }
      edges {
        node {
          id
          isWinner
          award {
            id
            text
            event {
              id
              text
            }
            eventEdition {
              id
              year
              event {
                id
                text
              }
            }
          }
          category {
            text
          }
          awardedEntities {
            __typename
            ... on AwardedNames {
              names {
                id
                nameText {
                  text
                }
              }
            }
            ... on AwardedTitles {
              secondaryAwardNames {
                name {
                  id
                  nameText {
                    text
                  }
                }
                note {
                  plainText
                }
              }
            }
          }
          notes {
            plainText
          }
          forEpisodes {
            id
            titleText {
              text
            }
          }
        }
      }
    }
  }
}
"""

NAME_QUERY = """
query NameDetail($id: ID!) {
  name(id: $id) {
    id
    nameText {
      text
    }
    primaryImage {
      url
    }
    bio {
      text {
        plainText
      }
    }
    height {
      displayableProperty {
        value {
          plainText
        }
      }
    }
    primaryProfessions {
      category {
        id
      }
    }
    birthDate {
      date
    }
    birthLocation {
      text
    }
    deathDate {
      date
    }
    deathLocation {
      text
    }
    deathCause {
      text
    }
    knownForV2 {
      credits {
        title {
          id
          titleText {
            text
          }
        }
        creditedRoles(first: 10) {
          edges {
            node {
              text
            }
          }
        }
      }
    }
    professions {
      professionCategory {
        linkedCreditCategory {
          categoryId
        }
      }
    }
    creditGroupings(first: 50) {
      edges {
        node {
          grouping {
            groupingId
            text
          }
          credits(first: 250) {
            edges {
              node {
                title {
                  id
                  originalTitleText {
                    text
                  }
                  titleText {
                    text
                  }
                  titleType {
                    id
                  }
                  primaryImage {
                    url
                  }
                  releaseYear {
                    year
                  }
                  productionStatus {
                    currentProductionStage {
                      id
                    }
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""

SEASON_EPISODES_QUERY = """
query SeasonEpisodes($id: ID!, $season: String!, $after: ID) {
  title(id: $id) {
    id
    episodes {
      seasons {
        number
      }
      totalEpisodes: episodes(first: 1) {
        total
      }
      topRated: episodes(first: 1, sort: { by: RATING, order: DESC }) {
        edges {
          node {
            id
            ratingsSummary {
              aggregateRating
              voteCount
            }
          }
        }
      }
      topTenEpisodes: episodes(first: 10, sort: { by: RATING, order: DESC }) {
        edges {
          node {
            id
            ratingsSummary {
              aggregateRating
              voteCount
            }
          }
        }
      }
      episodes(first: 250, after: $after, filter: { includeSeasons: [$season] }) {
        total
        pageInfo {
          hasNextPage
          endCursor
        }
        edges {
          node {
            id
            titleText {
              text
            }
            titleType {
              id
            }
            releaseYear {
              year
            }
            releaseDate {
              year
              month
              day
            }
            primaryImage {
              url
            }
            plot {
              plotText {
                plainText
              }
            }
            ratingsSummary {
              aggregateRating
              voteCount
            }
            series {
              episodeNumber {
                seasonNumber
                episodeNumber
              }
            }
          }
        }
      }
    }
  }
}
"""

ALL_EPISODES_QUERY = """
query AllEpisodes($id: ID!, $after: ID) {
  title(id: $id) {
    id
    episodes {
      episodes(first: 250, after: $after) {
        total
        pageInfo {
          hasNextPage
          endCursor
        }
        edges {
          node {
            id
            titleText {
              text
            }
            titleType {
              id
            }
            releaseYear {
              year
            }
            releaseDate {
              year
              month
              day
            }
            primaryImage {
              url
            }
            plot {
              plotText {
                plainText
              }
            }
            ratingsSummary {
              aggregateRating
              voteCount
            }
            runtime {
              seconds
            }
            titleGenres {
              genres {
                genre {
                  text
                }
              }
            }
            series {
              episodeNumber {
                seasonNumber
                episodeNumber
              }
            }
          }
        }
      }
    }
  }
}
"""
