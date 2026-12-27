import { references } from "../snapshot";
import { articles } from "../source";
import { pages, route, anchor } from "../data";
export function GET() {
	const index = articles.slice(0, -1).flatMap((chapter, i) =>
		chapter.map(([title, html]) => {
			const text = html
				.replace(/<math[\s\S]*?<\/math>/g, " ")
				.replace(/<[^>]*>/g, " ")
				.replaceAll("&amp;", "&")
				.replaceAll("&lt;", "<")
				.replaceAll("&gt;", ">")
				.replace(/\s+/g, " ")
				.trim();
			return [
				pages[i][1] + " · " + title,
				text,
				route(i) + "#" + anchor(title),
			];
		}),
	);
	return new Response(
		JSON.stringify([
			...index,
			...Array.from(references, ([id, [label, url]]) => [
				id,
				label + " · GitHub",
				url,
			]),
		]),
	);
}
