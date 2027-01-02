/* oxlint-disable typescript/consistent-type-imports -- NestJS uses runtime imports in decorator metadata. */
import { Controller, Get, Res, VERSION_NEUTRAL } from '@nestjs/common';
import { ApiExcludeController } from '@nestjs/swagger';
import type { Response } from 'express';
import { PrismaService } from '@/modules/prisma';

@ApiExcludeController()
@Controller({ path: 'health', version: VERSION_NEUTRAL })
export class HealthController {
  public constructor(private readonly _prisma: PrismaService) {}

  @Get()
  public async check(@Res() response: Response): Promise<void> {
    response.setHeader('Cache-Control', 'no-store');

    try {
      await this._prisma.$queryRaw`SELECT 1`;
      response.status(200).json({ status: 'ok' });
    } catch {
      response.status(503).json({ status: 'unavailable' });
    }
  }
}
