/** Production resolution target. Contains no fixtures or preview credentials. */
export async function handlePreview(): Promise<Response> {
	throw new Error('The development preview is unavailable in production.');
}
