// The same picture as opengraph-image.tsx, for X's twitter:image tag. Its metadata and segment
// config are written out here, not re-exported: Next reads them from this file.
import SpotShareImage from './opengraph-image';

export const alt = 'Surf forecast on Stormy Petrel';
export const size = { width: 1200, height: 630 };
export const contentType = 'image/png';
export const revalidate = 86400;
export const dynamic = 'force-static';

export default SpotShareImage;
