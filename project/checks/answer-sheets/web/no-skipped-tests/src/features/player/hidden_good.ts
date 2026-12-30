type Page = { skip: number; take: number }

const numbers = Array.from({ length: 100 }, (_, index) => index + 1)

export function loadPage({ skip, take }: Page) {
  return numbers.slice(skip, skip + take)
}

export function only<T>(items: T[], keep: (item: T) => boolean) {
  return items.filter(keep)
}

export async function songsAfter(db: { songs: { skip: (count: number) => Promise<string[]> } }, count: number) {
  return db.songs.skip(count)
}

export const tour = {
  skip() {
    localStorage.setItem('tour', 'skipped')
  },
}

export function endTour() {
  tour.skip()
}
