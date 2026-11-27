import { dev } from '$app/env';
import { SMARTSTOCK_PREVIEW } from '$app/env/private';
export const previewMode = dev && SMARTSTOCK_PREVIEW === '1';
