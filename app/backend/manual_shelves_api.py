from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from management_api import TypeFields
import manual_shelves

class Incorporate(BaseModel):
    model_config=ConfigDict(extra='forbid')
    review_version:StrictInt=Field(ge=1)
    label:str=Field(min_length=1,max_length=120)
    location:str=Field(min_length=1,max_length=120)
    store_codes:list[str]=Field(min_length=1,max_length=1000)
    type_id:str=''
    new_type:TypeFields|None=None

def router(require_user,require_admin):
    api=APIRouter(prefix='/api/manual-shelves',tags=['Góndolas manuales'])
    @api.get('')
    def alerts(store:str='',user=Depends(require_user)):
        return manual_shelves.alerts(user,store)
    @api.post('/{reading_id}/incorporate')
    def incorporate(reading_id:int,body:Incorporate,user=Depends(require_admin)):
        return manual_shelves.incorporate(reading_id,body.model_dump(),user['username'])
    return api
