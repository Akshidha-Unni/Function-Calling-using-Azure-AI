import requests
from openai import AzureOpenAI
import openai
import dotenv
import os
import json

dotenv.load_dotenv()

client = AzureOpenAI(
  azure_endpoint = os.environ['API_BASE'], 
  api_key = os.environ['OPENAI_API_KEY'],  
  api_version = "2024-12-01-preview"
  )

deployment=os.environ['AZURE_OPENAI_DEPLOYMENT']

#step 1 - Creating Messages
messages =[{"role":"user", "content":"Find me a good course for a beginner student to learn Azure"}]

#step 2 - Creating Functions (Defining the function and its parameters)
#We use just one function here search_courses but we can have multiple functions.
#Note : Functions are included in the system message to the LLM and will be included in the amount of available tokens you have available.
#We create the function as an array of items. Each item is a fucntion and has properties : name, description, and parameters.
functions = [
    {
        "name":"search_courses", #name of the function
        "description":"Retrieves courses from the search index based on the parameters provided", #description of how the fucntion works
        "parameters":{ #A list of values and format that you want the model to produce in its response. 
            #It consists of items with properties - type , properties: name, type, description.
            #inside this parameter item we specify the properties (role, product, level - for this particular scenario)
            "type":"object",# data type of the properties will be stored in
            "properties":{
                "role":{
                    "type":"string",
                    "description":"The role of the learner (i.e. developer, data scientist, student, etc.)"
            },
            "product":{
               "type":"string",
               "description":"The product that the lesson is covering (i.e. Azure, Power BI, etc.)"
            },
            "level":{
               "type":"string",
               "description":"The level of experience the learner has prior to taking the course (i.e. beginner, intermediate, advanced)"
            }
        },
        "required":[ #required property for the fucntion call to be completed.
            "role"
        ]        
      }
    }
]

#step 3 - Making the function call 
#Add this functions to the resquest.
response = client.chat.completions.create(model=deployment,
                                        messages=messages,
                                        functions=functions,#we assign the defined functions to functions
                                        function_call="auto")#tHis is optional , but 'auto' means we will let the LLM decide which fucntion should be called based on the user message rather than assigning it ourselves.
response_message = response.choices[0].message
print(response_message) #this returns the function called and with the arguments property in JSON response.
#this will have three arguments - role:student ,product:Azure and level:beginner extracted from the messages.


#Integrating Function Calls into an Application
#Define the fucntion that will call the Microsoft Learn API to get a list of courses:
def search_courses(role, product, level):
  url = "https://learn.microsoft.com/api/catalog/"
  params = { #matches with the parameters defined in the functions.
     "role": role,
     "product": product,
     "level": level
  }
  response = requests.get(url, params=params)
  modules = response.json()["modules"]
  results = []
  for module in modules[:5]:
     title = module["title"]
     url = module["url"]
     results.append({"title": title, "url": url})
  return str(results)

#To see if we need to call a Python function, we need to look into the LLM response and see if function_call is part of it and call the pointed-out function.
#We do this after figuring out which function did the LLM call for the current message (Because in real-time applications we can have multiple function)
# Check if the model wants to call a function
if response_message.function_call.name:
 print("Recommended Function call:")
 print(response_message.function_call.name)
 print()

 # Call the function.
 function_name = response_message.function_call.name

 available_functions = {
         "search_courses": search_courses,
 }
 function_to_call = available_functions[function_name] #function_to_call expects named parameters.

 function_args = json.loads(response_message.function_call.arguments) #function args is a list of arguments.
 function_response = function_to_call(**function_args) #This is using argument unpacking with ** to call a function
 #Here function_to_call(**function_args) essential means function_to_call(role, product, level), this is unpacked using **

 print("Output of function call:")
 print(function_response)
 print(type(function_response))


 # Add the assistant response and function response to the messages
 messages.append( # adding assistant response to messages
     {
         "role": response_message.role,
         "function_call": {
             "name": function_name,
             "arguments": response_message.function_call.arguments,
         },
         "content": None
     }
 )
 messages.append( # adding function response to messages
     {
         "role": "function",
         "name": function_name,
         "content":function_response,
     }
 )

print("Messages in next request:")
print(messages)
print()

#we send the function call response appended to the messages as a new prompt to get the final response of the list of courses.
second_response = client.chat.completions.create(
   messages=messages,
   model=deployment,
   function_call="auto",
   functions=functions,
   temperature=0
      )  # get a new response from GPT where it can see the function response

print(second_response.choices[0].message)