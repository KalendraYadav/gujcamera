import { BadRequestException } from '@nestjs/common';
import * as dns from 'dns/promises';
import * as net from 'net';

export interface SsrfValidationOptions {
  allowedProtocols?: string[];
  allowPrivateCidrsEnv?: string;
  allowHostsEnv?: string;
  isProduction?: boolean;
}

export interface ValidatedOutboundUrl {
  url: URL;
  hostname: string;
  resolvedAddresses: string[];
  port: number;
}

const DEFAULT_ALLOWED_PROTOCOLS = ['rtsp:', 'rtsps:', 'http:', 'https:'];

const BLOCKED_METADATA_HOSTS = new Set([
  '169.254.169.254',
  'metadata.google.internal',
  'metadata.goog',
  'metadata',
  '100.100.100.200',
  'fd00:ec2::254',
]);

function ipv4ToInt(ip: string): number {
  const parts = ip.split('.').map(Number);
  return (((parts[0] << 24) >>> 0) + ((parts[1] << 16) >>> 0) + ((parts[2] << 8) >>> 0) + parts[3]) >>> 0;
}

function ipMatchesCidrV4(ip: string, cidr: string): boolean {
  const [rangeIp, prefixStr] = cidr.split('/');
  if (!net.isIPv4(ip) || !net.isIPv4(rangeIp)) return false;
  const prefix = prefixStr === undefined ? 32 : Number(prefixStr);
  if (Number.isNaN(prefix) || prefix < 0 || prefix > 32) return false;
  if (prefix === 0) return true;
  const mask = (0xffffffff << (32 - prefix)) >>> 0;
  return (ipv4ToInt(ip) & mask) === (ipv4ToInt(rangeIp) & mask);
}

function normalizeIpv6(ip: string): string {
  return ip.toLowerCase().replace(/^\[|\]$/g, '').split('%')[0];
}

function isIpv4MappedIpv6(ip: string): string | null {
  const lower = normalizeIpv6(ip);
  if (lower.startsWith('::ffff:')) {
    const candidate = lower.slice(7);
    if (net.isIPv4(candidate)) return candidate;
  }
  return null;
}

function isAlwaysBlockedIp(rawIp: string): boolean {
  const mappedV4 = isIpv4MappedIpv6(rawIp);
  const ip = mappedV4 || normalizeIpv6(rawIp);

  if (BLOCKED_METADATA_HOSTS.has(ip)) return true;

  if (net.isIPv4(ip)) {
    // 0.0.0.0/8 (unspecified), 169.254.0.0/16 (link-local/cloud metadata), 224.0.0.0/4 (multicast), 240.0.0.0/4 (reserved)
    if (
      ipMatchesCidrV4(ip, '0.0.0.0/8') ||
      ipMatchesCidrV4(ip, '169.254.0.0/16') ||
      ipMatchesCidrV4(ip, '224.0.0.0/4') ||
      ipMatchesCidrV4(ip, '240.0.0.0/4')
    ) {
      return true;
    }
    return false;
  }

  if (net.isIPv6(ip)) {
    if (
      ip === '::' ||
      ip.startsWith('fe80:') || // Link-local IPv6
      ip.startsWith('ff') // Multicast IPv6
    ) {
      return true;
    }
  }

  return false;
}

function isLoopbackIp(rawIp: string): boolean {
  const mappedV4 = isIpv4MappedIpv6(rawIp);
  const ip = mappedV4 || normalizeIpv6(rawIp);
  if (net.isIPv4(ip)) {
    return ipMatchesCidrV4(ip, '127.0.0.0/8');
  }
  return ip === '::1';
}

function isPrivateNetworkIp(rawIp: string): boolean {
  const mappedV4 = isIpv4MappedIpv6(rawIp);
  const ip = mappedV4 || normalizeIpv6(rawIp);
  if (net.isIPv4(ip)) {
    return (
      ipMatchesCidrV4(ip, '10.0.0.0/8') ||
      ipMatchesCidrV4(ip, '172.16.0.0/12') ||
      ipMatchesCidrV4(ip, '192.168.0.0/16') ||
      ipMatchesCidrV4(ip, '100.64.0.0/10')
    );
  }
  if (net.isIPv6(ip)) {
    return ip.startsWith('fc') || ip.startsWith('fd');
  }
  return false;
}

function parseAllowlist(raw?: string): string[] {
  if (!raw || typeof raw !== 'string') return [];
  return raw
    .split(/[,;]/)
    .map((v) => v.trim().toLowerCase())
    .filter(Boolean);
}

function isIpExplicitlyAllowed(rawIp: string, allowedCidrs: string[]): boolean {
  const mappedV4 = isIpv4MappedIpv6(rawIp);
  const ip = mappedV4 || normalizeIpv6(rawIp);
  for (const entry of allowedCidrs) {
    if (entry.includes('/') && net.isIPv4(ip)) {
      if (ipMatchesCidrV4(ip, entry)) return true;
    } else if (ip === entry) {
      return true;
    }
  }
  return false;
}

/**
 * Validates any outbound camera/gateway URL against SSRF, cloud metadata, loopback, and DNS-rebinding attacks.
 * Private CCTV subnets are permitted ONLY when explicitly matched by CAMERA_ALLOWED_CIDRS / CAMERA_ALLOWED_HOSTS
 * (or in non-production dev/test environments when targeting approved simulation hosts).
 */
export async function validateOutboundCameraUrl(
  rawUrl: string,
  options: SsrfValidationOptions = {},
): Promise<ValidatedOutboundUrl> {
  if (!rawUrl || typeof rawUrl !== 'string') {
    throw new BadRequestException({
      error_code: 'SSRF_VALIDATION_FAILED',
      message: 'Outbound camera URL is required',
    });
  }

  let parsed: URL;
  try {
    parsed = new URL(rawUrl.trim());
  } catch {
    throw new BadRequestException({
      error_code: 'INVALID_STREAM_URL',
      message: 'Malformed camera endpoint URL',
    });
  }

  const allowedProtocols = options.allowedProtocols || DEFAULT_ALLOWED_PROTOCOLS;
  if (!allowedProtocols.includes(parsed.protocol.toLowerCase())) {
    throw new BadRequestException({
      error_code: 'UNSUPPORTED_PROTOCOL_SCHEME',
      message: `Unsupported protocol scheme '${parsed.protocol}'. Allowed: ${allowedProtocols.join(', ')}`,
    });
  }

  const hostname = normalizeIpv6(parsed.hostname);
  if (!hostname) {
    throw new BadRequestException({
      error_code: 'INVALID_STREAM_URL',
      message: 'Camera URL must specify a valid hostname or IP address',
    });
  }

  if (BLOCKED_METADATA_HOSTS.has(hostname)) {
    throw new BadRequestException({
      error_code: 'SSRF_BLOCKED_DESTINATION',
      message: `Destination host '${hostname}' is blocked by network security policy`,
    });
  }

  const isProd =
    options.isProduction ?? process.env.NODE_ENV === 'production';

  const allowedCidrs = parseAllowlist(
    options.allowPrivateCidrsEnv ?? process.env.CAMERA_ALLOWED_CIDRS,
  );
  const allowedHosts = new Set(
    parseAllowlist(options.allowHostsEnv ?? process.env.CAMERA_ALLOWED_HOSTS),
  );

  // In non-production dev/test environments, allow explicit local simulation services unless strict mode set
  if (!isProd && allowedHosts.size === 0 && allowedCidrs.length === 0) {
    allowedHosts.add('video-gateway');
    allowedHosts.add('simulator');
    allowedCidrs.push('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16');
  }

  const hostInAllowlist = allowedHosts.has(hostname);

  // Resolve DNS to inspect concrete target IPs and mitigate DNS rebinding
  let resolvedAddresses: string[] = [];
  if (net.isIP(hostname)) {
    resolvedAddresses = [hostname];
  } else {
    try {
      const records = await dns.lookup(hostname, { all: true, verbatim: true });
      resolvedAddresses = records.map((r) => r.address);
    } catch {
      // Host might be an internal Docker alias or offline host during unit/offline validation
      if (!hostInAllowlist && isProd) {
        throw new BadRequestException({
          error_code: 'DNS_RESOLUTION_FAILED',
          message: `Camera hostname '${hostname}' could not be resolved safely`,
        });
      }
    }
  }

  for (const addr of resolvedAddresses) {
    if (isAlwaysBlockedIp(addr)) {
      throw new BadRequestException({
        error_code: 'SSRF_BLOCKED_DESTINATION',
        message: `Resolved destination '${addr}' belongs to a restricted metadata/link-local/reserved network`,
      });
    }

    if (isLoopbackIp(addr)) {
      const loopbackExplicitlyAllowed =
        hostInAllowlist || isIpExplicitlyAllowed(addr, allowedCidrs);
      // In production never allow loopback unless explicitly added by administrator to CAMERA_ALLOWED_CIDRS
      if (isProd ? !loopbackExplicitlyAllowed : !hostInAllowlist && !isIpExplicitlyAllowed(addr, allowedCidrs) && process.env.NODE_ENV !== 'test') {
        throw new BadRequestException({
          error_code: 'SSRF_BLOCKED_LOOPBACK',
          message: `Loopback destination '${addr}' is blocked unless explicitly allowlisted`,
        });
      }
    }

    if (isPrivateNetworkIp(addr)) {
      const privateAllowed = hostInAllowlist || isIpExplicitlyAllowed(addr, allowedCidrs);
      if (!privateAllowed) {
        throw new BadRequestException({
          error_code: 'SSRF_BLOCKED_PRIVATE_NETWORK',
          message: `Private network IP '${addr}' is not in administrator-approved CAMERA_ALLOWED_CIDRS`,
        });
      }
    }
  }

  const defaultPort =
    parsed.protocol === 'https:' || parsed.protocol === 'rtsps:'
      ? 443
      : parsed.protocol === 'http:'
      ? 80
      : 554;
  const port = parsed.port ? Number(parsed.port) : defaultPort;

  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new BadRequestException({
      error_code: 'INVALID_STREAM_PORT',
      message: `Invalid destination port '${parsed.port}'`,
    });
  }

  return {
    url: parsed,
    hostname,
    resolvedAddresses,
    port,
  };
}
