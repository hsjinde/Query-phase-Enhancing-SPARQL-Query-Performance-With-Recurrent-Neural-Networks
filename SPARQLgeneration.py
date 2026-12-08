'''
question = 'For which games are Sam Loyd and Eric Schiller both famous?'

Class = {}
E = ['Sam Loyd', 'Eric Schiller']
R = []
C = []
RR = ['famous']

NamedEntity = {'Sam Loyd': '<http://dbpedia.org/resource/Sam_Loyd>@',
 'Eric Schiller': '<http://dbpedia.org/resource/Eric_Schiller>@'}

Property = {'famous': ['<http://dbpedia.org/property/famousResidents>',
  '<http://dbpedia.org/property/famousPact>',
  '<http://dbpedia.org/property/nearFamousVillage>',
  '<http://dbpedia.org/property/famousPeople>',
  '<http://dbpedia.org/property/famousPersonality>',
  '<http://dbpedia.org/property/famousFreerunningTeams>',
  '<http://dbpedia.org/property/famousPrat>',
  '<http://dbpedia.org/property/famousFor>',
  '<http://dbpedia.org/property/famousTemple>',
  '<http://dbpedia.org/property/famousFlights>',
  '<http://dbpedia.org/property/famousPract.>',
  '<http://dbpedia.org/property/famousPract>',
  '<http://dbpedia.org/ontology/battle>',
  '<http://dbpedia.org/ontology/knownFor>',
  '<http://dbpedia.org/property/famousChowk>']}

Property = {'famous': [
  '<http://dbpedia.org/property/famousPact>',
  '<http://dbpedia.org/property/famousFor>',
  '<http://dbpedia.org/ontology/knownFor>',]}

template = 'AA'
'''


'''
question = 'In which films did Julia Roberts as well as Richard Gere play?'

E = ['Julia Roberts', 'Richard Gere']
R = ['play']
C = ['films']
RR = []
NamedEntity = {'Julia Roberts': '<http://dbpedia.org/resource/Julia_Roberts>@',
 'Richard Gere': '<http://dbpedia.org/resource/Richard_Gere>@'}

Property = {'play':['<http://dbpedia.org/ontology/starring>',
            '<http://dbpedia.org/ontology/college>',
            '<http://dbpedia.org/property/play>']}
Class = {'films': '<http://dbpedia.org/ontology/Film>@<http://dbpedia.org/ontology/FilmFestival>@'}
template = 'BBB'
'''
'''
question = 'What is the alma mater of the scientist who is known for Rational analysis'

E = ['Rational analysis']
R = ['alma mater', 'known']
RR= []
C = ['scientist']
NamedEntity = {'Rational analysis': '<http://dbpedia.org/resource/Rational_analysis>@'}
Property = {'alma mater': ['<http://dbpedia.org/property/almaMaters>',
  '<http://dbpedia.org/ontology/almaMater>',
  '<http://dbpedia.org/property/almaMater>'],
 'known': ['<http://dbpedia.org/property/asKnownAs>',
  '<http://dbpedia.org/ontology/knownFor>',
  '<http://dbpedia.org/property/knownAs>']}
Class = {'scientist': '<http://dbpedia.org/ontology/Scientist>@'}
template = 'bbc'
'''
'''
question = 'Is camel of the chordate phylum'
E= ['camel', 'chordate']
R = ['phylum']
C=[]
RR= []

NamedEntity = {'camel': '<http://dbpedia.org/resource/Camel>@',
 'chordate': '<http://dbpedia.org/resource/Chordate>@'}
Property = {'phylum': ['<http://dbpedia.org/ontology/phylum>',
  '<http://dbpedia.org/property/unrankedPhylum>',
  '<http://dbpedia.org/property/phylum>',]}
Class = {}
template = 'D'
'''

from DBpediaQueries import DBpediaQueries
import copy


def split_uris(value):
    """把 'uri1@uri2@' 這種以 '@' 串接的字串拆成清單，並去掉空白欄位。

    不依賴結尾一定有 '@'：找不到類別時的 '?C'（或 '?C@'）都會得到 ['?C']。
    """
    if not value:
        return []
    return [part for part in value.split('@') if part.strip()]

def tolerance_queries(triples):
    """組合數過多時改用的單一三元組查詢：去重並只留含 ?ans 的三元組。"""
    return sorted({t for t in triples if '?ans' in t})

class SPARQLgeneration:

    def SPARQLgeneration(self, NamedEntity, Property, Class, E, R, RR, C, template):
        self.NamedEntity = NamedEntity
        self.Property = Property
        self.Class = Class
        self.E = copy.deepcopy(E)
        self.R = copy.deepcopy(R)
        self.C = copy.deepcopy(C)
        self.ans = []
        self.query_number = 0
        self.Tolerance = []
        # Per-call list of triple-pattern candidates, one entry per template
        # character. Previously these were stored in module-level globals
        # (globals()['Triple0'], ...), which was fragile and not reentrant.
        self.triples = []
        count = len(template)

        if RR !=[]:
            self.R = copy.deepcopy(RR)

        for i, label in enumerate(template):
            if label =='A':
                t = self.FunA()
            elif label == 'a':
                t = self.Funa()
            elif label=='B':
                t = self.FunB()
            elif label == 'b':
                t = self.Funb()
            elif label == 'C':
                t = self.FunC()
            elif label == 'c':
                t = self.Func()
            elif label=='D':
                t = self.FunD()
            else:
                print(label)
                print('some mistakes')
                t = []
            self.triples.append(t)

        #將triple組合成SPARQL
        S =[]
        if count == 1:
            S = self.C1()

        elif count == 2:
            S = self.C2()
            if S ==[]:
                S = self.C1()

        elif count == 3:
            S = self.C3()
            if S ==[]:
                S = self.C2()
            if S ==[]:
                S = self.C1()
        else:
            # No combinator for templates of length 0 or >3; fail loudly
            # instead of silently returning an empty answer set.
            print('警告: 不支援的 template 長度 (count =', count, ')，無法產生查詢')

        S = list(set(S))
        print('number of Query : ',len(S))
        print('find triple : ',self.query_number)
        
        if len(S) > 50000:
            # 組合太多時退回單一三元組，但只保留含 ?ans 的三元組；
            # 只有 ?x 的三元組會把中間變數當成答案回傳。
            S = tolerance_queries(self.Tolerance)
        
        dbq = DBpediaQueries()
        dbq.clearResult()
        result_set = []
        for i in S:
            if '?ans' in i:
                dbq.executeSparql('?ans', i)
            elif '?x' in i:
                dbq.executeSparql('?x', i)
            else:
                dbq.executeSparql_ask('', i)
            
            re = copy.deepcopy(dbq.getQueryResult())
            result_set.append(re)
            dbq.clearResult()
        for i in result_set:
            if i != []:
                for j in i:
                    self.ans.append(j)
        return self.ans, len(S), self.query_number
    
    def C1(self):
        S=[]
        for i in self.triples[0]:
            S.append(i)
        return S

    def C2(self):
        S=[]
        for i in self.triples[0]:
            for j in self.triples[1]:
                SPARQL = i+ j
                S.append(SPARQL)
        return S
    def C3(self):
        S=[]
        for i in self.triples[0]:
            for j in self.triples[1]:
                for k in self.triples[2]:
                    SPARQL = i+ j+ k
                    S.append(SPARQL)
        return S
    def Looking_Triple(self, target, temp):
        Triple = []
        dbq = DBpediaQueries()
        for t in temp:
            dbq.clearResult()
            dbq.executeSparql(target , t)
            re = []
            self.query_number +=1
            re = copy.deepcopy(dbq.getQueryResult())
            dbq.clearResult()
            if re != []:
                Triple.append(t)
                self.Tolerance.append(t)
        return Triple
    
    def FunA(self):             
        Triple = []
        print('篩選有效的RDF triple...')
        for i, entity in enumerate(self.E):
            temp = []
            for relation in self.R:
                e = self.NamedEntity.get(entity).split('@')        
                e.pop(len(e)-1) #去掉最後一個空白，split('@')後會多一個空白欄位
                r = self.Property.get(relation)
                for uri_e in e:
                    for uri_r in r:
                      triple = uri_e + ' '+ uri_r+ ' ?ans.' 
                      temp.append(triple)
            temp = list(set(temp))
            Triple = self.Looking_Triple('?ans', temp)
            if Triple != []:
                self.E.pop(i)
                break
        return Triple
    
    def Funa(self):             
        Triple = []
        print('篩選有效的RDF triple...')
        for i, entity in enumerate(self.E):
            temp = []
            for relation in self.R:
                e = self.NamedEntity.get(entity).split('@')        
                e.pop(len(e)-1) #去掉最後一個空白，split('@')後會多一個空白欄位
                r = self.Property.get(relation)
                for uri_e in e:
                    for uri_r in r:
                      triple = uri_e + ' '+ uri_r+ ' ?x.' 
                      temp.append(triple)
            temp = list(set(temp))
            Triple = self.Looking_Triple('?x', temp)
            if Triple != []:
                self.E.pop(i)
                break
        return Triple
    
    def FunB(self):
        if self.C !=[]:
            # 每次呼叫只消耗一個類別片語：用 C[0] 產生三元組後再 pop(0)。
            # 舊版在迴圈內重設 Triple，結果用的是最後一個片語卻移除第一個。
            Triple = [] #用來裝所有triples
            for c in split_uris(self.Class.get(self.C[0])):
                if c =='?C':
                    print('未比對到類別實體')
                    triple = '?ans rdf:type ?C.'
                else:
                    print('有比對到類別實體:',c)
                    triple = '?ans rdf:type ' + c +'.' #將Class字典找到的實體都產生SPARQL(?ans，type，C)
                Triple.append(triple)
            self.C.pop(0) 
        else:
            Triple = []
            print('篩選有效的RDF triple...')
            for i, entity in enumerate(self.E):
                temp = []
                for relation in self.R:
                    e = self.NamedEntity.get(entity).split('@')        
                    e.pop(len(e)-1) #去掉最後一個空白，split('@')後會多一個空白欄位
                    r = self.Property.get(relation)
                    for uri_e in e:
                        for uri_r in r:
                          triple = '?ans '+ uri_r+ ' '+ uri_e+ '.' 
                          temp.append(triple)
                temp = list(set(temp))
                Triple = self.Looking_Triple('?ans', temp)
                if Triple != []:
                    self.E.pop(i)
                    break
        return Triple    
    
    def Funb(self):           
        if self.C !=[]:
            # 每次呼叫只消耗一個類別片語：用 C[0] 產生三元組後再 pop(0)。
            # 舊版在迴圈內重設 Triple，結果用的是最後一個片語卻移除第一個。
            Triple = [] #用來裝所有triples
            for c in split_uris(self.Class.get(self.C[0])):
                if c =='?C':
                    print('未比對到類別實體')
                    triple = '?x rdf:type ?C.'
                else:
                    print('有比對到類別實體:',c)
                    triple = '?x rdf:type ' + c +'.' #將Class字典找到的實體都產生SPARQL(?x，type，C)
                Triple.append(triple)
            self.C.pop(0) 
        else:
            Triple = []
            print('篩選有效的RDF triple...')
            for i, entity in enumerate(self.E):
                temp = []
                for relation in self.R:
                    e = self.NamedEntity.get(entity).split('@')        
                    e.pop(len(e)-1) #去掉最後一個空白，split('@')後會多一個空白欄位
                    r = self.Property.get(relation)
                    for uri_e in e:
                        for uri_r in r:
                          triple = '?x '+ uri_r+' '+uri_e+ '.' 
                          temp.append(triple)
                temp = list(set(temp))
                Triple = self.Looking_Triple('?x', temp)
                if Triple != []:
                    self.E.pop(i)
                    break
        return Triple   
        
    def FunC(self):             
        Triple = []
        for relation in self.R:
            r = self.Property.get(relation)
            for uri_r in r:
                triple =  '?ans '+ uri_r +' ?x.' 
                Triple.append(triple)
                               
        self.R.pop(0) 
        return Triple 
        
    def Func(self):             
        Triple = []
        for relation in self.R:
            r = self.Property.get(relation)
            for uri_r in r:
                triple =  '?x '+ uri_r +' ?ans.' 
                Triple.append(triple)
                               
        self.R.pop(0) 
        return Triple 
        
    def FunD(self):                    
        Triple = []
        try:
            E1 = self.E.pop()
            E2 = self.E.pop()
        except Exception:
            return Triple
        
        e1 = self.NamedEntity.get(E1).split('@')
        e1.pop(len(e1)-1)
        
        e2 = self.NamedEntity.get(E2).split('@')
        e2.pop(len(e2)-1)
        for relation in self.R:
            r = self.Property.get(relation)
            for uri_e1 in e1:
                for uri_e2 in e2:
                    for uri_r in r:
                        triple = uri_e1 + ' '+ uri_r+ ' '+uri_e2 +'.'
                        Triple.append(triple)
                        triple = uri_e2 + ' '+ uri_r+ ' '+uri_e1 +'.'
                        Triple.append(triple)
        return Triple
    
    