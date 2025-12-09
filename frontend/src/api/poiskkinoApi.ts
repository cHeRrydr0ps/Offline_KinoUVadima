// src/api/poiskkinoApi.ts
export type PoiskKinoShort = { id: number; title: string; original_title: string; release_year?: string };
export type PoiskKinoDetails = {
  title?: string;
  original_title?: string;
  overview?: string;
  release_year?: string;
  runtime?: number;
  vote_average?: number;
  poster_url?: string | null;
  trailer_url?: string | null;
  countries?: string;
  genres?: Array<{ name: string }>;
};

export async function poiskKinoSearch(q: string): Promise<PoiskKinoShort[]> {
  const res = await fetch(`/api/poiskkino/search?q=${encodeURIComponent(q)}`, { credentials: "include" });
  if (!res.ok) throw new Error("poiskkino search failed");
  const data = await res.json();
  return Array.isArray(data?.results) ? data.results : [];
}

export async function poiskKinoMovie(id: number): Promise<PoiskKinoDetails> {
  const res = await fetch(`/api/poiskkino/movie/${id}`, { credentials: "include" });
  if (!res.ok) throw new Error("poiskkino details failed");
  return await res.json();
}
