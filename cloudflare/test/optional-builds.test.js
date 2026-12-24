import test from 'node:test';
import assert from 'node:assert/strict';
import {initialCatalog,validatePublication,checkCatalog} from '../src/catalog.js';

test('text, map and mixed publications accept an empty game build',()=>{
  const cat=initialCatalog(), hash='a'.repeat(64);
  cat.components.map.publish_enabled=true;
  for(const updates of [{text:hash},{map:hash},{text:hash,map:hash}]) {
    assert.deepEqual(validatePublication(cat,{
      id:'release1',updates,game_builds:[],compatibility:'unverified-build'
    },{admin:true}),{});
  }
  cat.versions.push({id:'map1',component:'map',sha256:hash,size:10,
    game_builds:[],compatibility:'unverified-build'});
  checkCatalog(cat);
});

test('a buildless publication can inherit a versioned map',()=>{
  const cat=initialCatalog(), hash='a'.repeat(64);
  cat.versions.push({id:'map1',component:'map',sha256:hash,size:10,
    game_builds:['previous-build'],compatibility:'previous-group'});
  cat.releases.push({id:'previous-release',components:{map:'map1'}});
  assert.deepEqual(validatePublication(cat,{
    id:'next-release',base:'previous-release',updates:{text:hash},
    game_builds:[],compatibility:'unverified-build'
  },{admin:true}),{map:'map1'});
  cat.versions[0].withdrawn=true;
  assert.throws(()=>validatePublication(cat,{
    id:'next-release',base:'previous-release',updates:{text:hash},
    game_builds:[],compatibility:'unverified-build'
  },{admin:true}));
});
