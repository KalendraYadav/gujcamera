import { Request, Response, NextFunction } from 'express';
import * as zlib from 'zlib';

const COMPRESSIBLE_CONTENT_TYPE_RE = /^(application\/json|text\/|application\/javascript|application\/xml|image\/svg\+xml)/i;
const MIN_COMPRESS_BYTES = 1024;

/**
 * Lightweight zero-dependency gzip compression middleware for JSON and text HTTP payloads.
 * Skips already-encoded responses, binary streams, small payloads (< 1 KiB), and 204/304 statuses.
 */
export function httpCompressionMiddleware(req: Request, res: Response, next: NextFunction): void {
  const acceptEncoding = String(req.headers['accept-encoding'] || '');
  if (!acceptEncoding.toLowerCase().includes('gzip') || req.headers['x-no-compression']) {
    return next();
  }

  const origEnd = res.end.bind(res);

  res.end = function compressedEnd(
    chunk?: any,
    encodingOrCallback?: BufferEncoding | (() => void),
    cb?: () => void,
  ): Response {
    let encoding: BufferEncoding | undefined;
    let callback = cb;

    if (typeof encodingOrCallback === 'function') {
      callback = encodingOrCallback;
    } else if (typeof encodingOrCallback === 'string') {
      encoding = encodingOrCallback;
    }

    const contentType = String(res.getHeader('Content-Type') || '');
    const cacheControl = String(res.getHeader('Cache-Control') || '');
    const existingEncoding = res.getHeader('Content-Encoding');

    const canCompress =
      !res.headersSent &&
      !existingEncoding &&
      res.statusCode !== 204 &&
      res.statusCode !== 304 &&
      !cacheControl.toLowerCase().includes('no-transform') &&
      COMPRESSIBLE_CONTENT_TYPE_RE.test(contentType) &&
      (Buffer.isBuffer(chunk) || typeof chunk === 'string');

    if (typeof chunk === 'function') {
      return origEnd(chunk);
    }

    if (canCompress) {
      const rawBuffer = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk, encoding || 'utf8');
      if (rawBuffer.length >= MIN_COMPRESS_BYTES) {
        try {
          const gzipped = zlib.gzipSync(rawBuffer, { level: 6 });
          res.setHeader('Content-Encoding', 'gzip');
          res.setHeader('Vary', 'Accept-Encoding');
          res.setHeader('Content-Length', String(gzipped.length));
          return origEnd(gzipped, callback);
        } catch {
          // Fall back cleanly to uncompressed response if compression fails
        }
      }
    }

    if (encoding) {
      return origEnd(chunk, encoding, callback);
    }
    return origEnd(chunk, callback);
  } as Response['end'];

  next();
}
