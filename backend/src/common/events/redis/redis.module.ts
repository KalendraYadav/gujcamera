import { Global, Module } from '@nestjs/common';
import { ConfigModule } from '@nestjs/config';
import { RedisStreamClient } from './redis-stream.client';

@Global()
@Module({
  imports: [ConfigModule],
  providers: [RedisStreamClient],
  exports: [RedisStreamClient],
})
export class RedisModule {}
