import test from 'node:test';import assert from 'node:assert/strict';import {route,authorized} from './router.mjs';
test('start and menu',()=>{for(const c of ['/start','/menu','/start@mysoupsearchbot','m:menu'])assert.ok(route(c).reply_markup.inline_keyboard)});
test('callbacks',()=>{for(const c of ['m:search','m:help','m:status'])assert.ok(route(c).text)});
test('unknown command',()=>assert.match(route('/unknown').text,/menu/));
test('allowlist fails closed',()=>{assert.equal(authorized('',1),false);assert.equal(authorized('12, 34',34),true);assert.equal(authorized('12',1),false);assert.equal(authorized('12','12'),false)});
