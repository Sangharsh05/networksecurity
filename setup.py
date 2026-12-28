'''
The setup.py file is an essential part of packaging and distributing python projects.
It is used by setuptools (or distutils in older python versions) 
to defiine the configuration of your project, such as its metadata, dependencies, and more
'''
from setuptools import find_packages,setup
from typing import List

def get_requirements()->List[str]:
    """
    This function will return list of requirements
    """
    requirement_list:list[str]=[]
    try:
        with open("requirements.txt",'r') as file:
            #Read lines from the file
            lines=file.readlines()
            ## Process each line
            for line in lines:
                requirement=line.strip()
                ## ignore empty lines and -e.
                if requirement and not requirement.startswith('#') and requirement.replace(' ', '') not in {'-e.', '-e.'}:
                    requirement_list.append(requirement)
    except FileNotFoundError:
        print("requirements.txt file not found")

    return requirement_list

setup(
    name="networksecurity-phishing-detector",
    version="0.0.1",
    author="Sangharsh Manwar",
    author_email="manwarsangharsh05@gmail.com",
    packages=find_packages(),
    install_requires=get_requirements()
)
