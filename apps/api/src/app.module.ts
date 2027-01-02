/* oxlint-disable typescript/consistent-type-imports -- NestJS uses runtime imports in decorator metadata. */
import { Module, StandardSchemaSerializerInterceptor } from '@nestjs/common';
import { ConfigModule } from '@nestjs/config';
import { APP_FILTER, APP_INTERCEPTOR, APP_PIPE } from '@nestjs/core';
import { join } from 'node:path';
import { AllExceptionsFilter } from '@/common/filters';
import { createStandardSchemaValidationPipe } from '@/common/pipes';
import { HealthController } from '@/modules/health/health.controller';
import { PrismaModule } from '@/modules/prisma';
import { SharesModule } from '@/modules/shares';

@Module({
  controllers: [HealthController],
  imports: [
    ConfigModule.forRoot({
      isGlobal: true,
      envFilePath: [
        join(process.cwd(), '.env'),
        join(process.cwd(), '../../.env'),
      ],
    }),
    PrismaModule,
    SharesModule,
  ],
  providers: [
    {
      provide: APP_FILTER,
      useClass: AllExceptionsFilter,
    },
    {
      provide: APP_PIPE,
      useFactory: createStandardSchemaValidationPipe,
    },
    {
      provide: APP_INTERCEPTOR,
      useClass: StandardSchemaSerializerInterceptor,
    },
  ],
})
export class AppModule {}
