from google.oauth2.service_account import Credentials

from googleapiclient.discovery import build

import gspread

from typing import Optional

from langchain_core.tools import tool

from pydantic import BaseModel, Field

from langchain_openai import ChatOpenAI

from langchain_core.prompts import ChatPromptTemplate,MessagesPlaceholder

# from langchain_community.chat_message_histories import ChatMessageHistory

# from langchain_community.chat_message_histories import ChatMessageHistory

# from langchain_community.adapters.openai import convert_message_to_dict

# from langchain.memory import ConversationBufferMemory

from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory


# from langchain.agents import AgentExecutor,create_openai_tools_agent

from langchain_classic.agents import AgentExecutor, create_openai_tools_agent

import datetime
import os

from email.mime.text import MIMEText

import base64

API_KEY=""
SCOPES=[
    
    'https://www.googleapis.com/auth/calendar',
    'https://www.googleapis.com/auth/tasks',
    'https://www.googleapis.com/auth/spreadsheets',
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/gmail.send",
    
]

creds=Credentials.from_service_account_file("credentials.json",scopes=SCOPES)

# print(type(creds))

# print(creds)


calender_service=build("calendar","v3",credentials=creds)

tasks_service=build("tasks","v1",credentials=creds)

gc=gspread.authorize(creds)

gmail_service=build("gmail","v1",credentials=creds)


@tool

def send_email(receiver_email:str,subject:str,body:str) -> str:
    
    """Send an email to a specific receiver using the system's service account."""
    try:
        message=MIMEText(body)
        message["to"]=receiver_email
        message["subject"]=subject
        
        raw_message=base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
        
        create_message={"raw":raw_message}
        
        gmail_service.users().messages().send(userId="me",body=create_message).execute()
        
        return "Email sent successfully !!"
    
    except Exception as e:
        return f"Failed to send, {e}"
    
    


@tool
def google_tasks(title:str,notes:Optional[str]=None) -> str:
    """Create a new task in Google Tasks with a title and optional notes."""
    try:
        task_body={"title":title,"notes":notes}
        
        result=tasks_service.tasks().insert(tasklist="@default",body=task_body).execute()
        return "Done !!"
    
    except:
        return "Error !!!"
    
@tool
def google_calendar(summary:str,stat_time:str,end_time:str) -> str:
    
    """Create a new event in Google Calendar with a summary, start time, and end time."""
    
    try:
        
        event_body={
            "summary":summary,
            "start":{"dateTime":stat_time,"timeZone":"Africa/Cairo"},
            "end":{"dateTime":end_time,"timeZone":"Africa/Cairo"}
        }
        
        result=calender_service.events().insert(calendarId="salemsalemahmed761@gmail.com",body=event_body).execute()
        
        return "Done !!"
        
    except:
        
        return "error !!!"
    
    
tools=[google_tasks,google_calendar,send_email]


class SheetRow(BaseModel):
    
    action: str
    details: str
    status: str
    
structured_llm=ChatOpenAI(model="gpt-4o-mini",api_key=API_KEY,base_url="https://ai.hackclub.com/proxy/v1",temperature=0).with_structured_output(SheetRow)

prompt = ChatPromptTemplate.from_messages(
    [
        ("system","""
         
            You are a highly efficient, professional, and precise personal assistant. 
            You have direct access to Google Tasks and Google Calendar tools. 

            Your core responsibilities:
            1. Carefully analyze the user's input to identify their intent (whether they want to create a task/to-do or schedule an event/meeting).
            2. Extract all necessary parameters such as titles, notes, and specific date/time information.
            3. If the user mentions relative times (like 'tomorrow', 'next Monday', 'in 2 hours'), calculate the exact date and time using the 'Today' reference provided in the input.
            4. Execute the appropriate tool and provide a clear, concise confirmation response to the user.
            5. You send email to the distination of "mail" has all details and proccess which you did in the email.
                    
         """),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human","{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad")
    ]
)


main_llm=ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0,
    api_key=API_KEY,
    base_url="https://ai.hackclub.com/proxy/v1",
)

# memory=ConversationBufferMemory(memory_key="chat_history",return_messages=True)

agent= create_openai_tools_agent(main_llm,tools,prompt)

agent_executor = AgentExecutor(agent=agent,tools=tools,verbose=True)

chat_db=InMemoryChatMessageHistory()

agent_with_history=RunnableWithMessageHistory(
    agent_executor,
    lambda session_id:chat_db,
    input_messages_key="input",
    history_messages_key="chat_history"
)


def run_agent(user_message:str):
    
    print(f"You: {user_message}")
    
    now=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    full_input=f"Today: {now}. prompt:{user_message}"
    
    response=agent_with_history.invoke({"input":full_input},
                                       
                        config={"configurable":{"session_id":"user_session_1"}}
                                       
                                       )
    
    text=response["output"]
    
    print(f"AI : {text}")
    
    parser_input=f"""
    
    Analyze this operation description: '{text}' and extract the values for 'action', 'details', and 'status' to save them in the sheet.
    
    
    """
    
    sheet_data=structured_llm.invoke(parser_input)
    
    try:
        sheet=gc.open("agent_python").sheet1
        
        sheet.append_row([now,sheet_data.action,sheet_data.details,sheet_data.status])
        
        print("google sheet is done now")
    except Exception as e:
        print("google sheet broken-down")
        print(e)
        
    
print("wooork\n\n")
while True:
    
    user_prompt=input()
    
    if user_prompt=="exit":
        break
    
    run_agent(user_prompt)