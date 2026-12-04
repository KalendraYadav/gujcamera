import { NotFoundException } from '@nestjs/common';
import { AlertsService } from '../alerts/alerts.service';
import { VehiclesService } from './vehicles.service';

describe('Phase B Scalability, Cooldown & Data Truthfulness Regression Suite', () => {
  describe('AlertsService ALERT_COOLDOWN_SECONDS enforcement', () => {
    it('suppresses duplicate alert generation within cooldown window via atomic Redis lock', async () => {
      const ts = new Date('2026-10-08T10:00:00.000Z');
      const mockPrisma: any = {
        vehicleSighting: {
          findUnique: jest.fn().mockResolvedValue({
            id: 'sight-1',
            plateNormalized: 'GJ01AB1234',
            cameraId: 'cam-1',
            ts,
            confidence: 0.96,
            consensusOf: 5,
            frameRef: 's3://vault/1.jpg',
            camera: { id: 'cam-1', name: 'CAM-AHM-01', lat: 23.0, long: 72.5, department: { id: 'dept-ahm', name: 'Ahmedabad' } },
            vehicle: { plateNormalized: 'GJ01AB1234' },
          }),
        },
        watchlistEntry: {
          findMany: jest.fn().mockResolvedValue([
            {
              id: 'wl-entry-1',
              plateNormalized: 'GJ01AB1234',
              priority: 'CRITICAL',
              category: 'STOLEN_VEHICLE',
              reason: 'Stolen Creta',
              addedBy: 'admin',
              watchlist: { id: 'wl-1', name: 'Hotlist', department: { id: 'dept-ahm', name: 'Ahmedabad' } },
            },
          ]),
        },
        alert: {
          findFirst: jest.fn().mockResolvedValue(null),
          create: jest.fn(),
        },
      };

      const mockRedis: any = {
        setNxEx: jest.fn().mockResolvedValue(false), // Cooldown lock already held!
      };

      const service = new AlertsService(mockPrisma, undefined, mockRedis, {
        get: jest.fn(() => '300'),
      } as any);

      const res = await service.processSightingMatch('sight-1');
      expect(mockRedis.setNxEx).toHaveBeenCalledWith(
        'gujcamera:alert:cooldown:GJ01AB1234:wl-entry-1:cam-1',
        'sight-1',
        300,
      );
      expect(mockPrisma.alert.create).not.toHaveBeenCalled();
      expect(res.alerts_generated).toBe(0);
    });
  });

  describe('VehiclesService production demo fallback removal', () => {
    it('throws VEHICLE_NOT_FOUND instead of returning fabricated GJ01AB1234 data when ENABLE_DEMO_FALLBACK is unset', async () => {
      delete process.env.ENABLE_DEMO_FALLBACK;
      const mockPrisma: any = {
        vehicle: { findUnique: jest.fn().mockResolvedValue(null) },
      };

      const service = new VehiclesService(mockPrisma);
      await expect(
        service.findVehicleByPlate('GJ01AB1234', {
          id: 'u-1',
          email: 'inv@guj.gov',
          role: 'INVESTIGATOR',
          departmentId: 'dept-ahm',
        }),
      ).rejects.toThrow(NotFoundException);
    });
  });
});
